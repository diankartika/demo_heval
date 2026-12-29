# Demo seminar: evaluasi heuristik pada halaman web (hasil diproses sebelumnya)

Alur: **tangkap halaman di Mac → jalankan 3 model di Kaggle → agregasi + penandaan di Mac → demo (`periksa.py` atau web statis).**
Pipeline model dan prompt sama persis dengan eksperimen skripsi (18 konfigurasi + agregator regresi logistik).
Penandaan lokasi elemen adalah prototipe dan belum dievaluasi akurasinya.

```
demo_heval/
  urls.txt               daftar situs: URL | tujuan pengguna | target pengguna
  tangkap.py             langkah 1 (Mac)
  heval-demo/            dataset Kaggle (diisi tangkap.py + 3 berkas .py yang sudah ada)
  notebooks/             3 notebook Kaggle (Qwen3-VL, Gemma 3, Phi-4-multimodal)
  model_agregator.json   agregator final (dilatih pada 75 screen, label gabungan TBD = 0)
  proses_demo.py         langkah 3 (Mac, Python standar)
  web/index.html         web demo (data.js dan images/ dibuat oleh proses_demo.py)
  overlay.js             tampilan panel + kotak yang disuntikkan periksa.py ke halaman
  periksa.py             langkah 5: demo dari Terminal (URL -> browser -> replay -> laporan PDF)
```

## 1. Tangkap halaman (Mac)

```bash
cd demo_heval
pip install playwright
playwright install chromium
python3 tangkap.py urls.txt            # tambahkan --chrome untuk memakai Google Chrome yang terpasang
```

Jendela browser terbuka untuk tiap URL. Tutup banner cookie atau pop-up kalau perlu, atur posisi
scroll, lalu kembali ke Terminal:
- **Enter**: memotret posisi saat ini (viewport 1280 × 800). Bisa berkali-kali, misalnya bagian atas lalu setelah scroll.
- **l** + Enter: lanjut ke URL berikutnya. **q** + Enter: berhenti.

Saran: 1–2 potret per situs (5 situs → 5–10 screen). Jangan memotret halaman setelah login ke akun
pribadi (misalnya dashboard eLOK) karena berisi data pribadi; halaman login/beranda publik cukup.
Kalau situs menampilkan pemeriksaan "bukan robot", selesaikan sendiri atau lewati situs itu.

Setelah selesai, cek `heval-demo/screens.csv` (judul, deskripsi, tujuan, dan target pengguna)
karena kolom ini dibaca model pada varian farias_instrumen.

## 2. Jalankan model (Kaggle)

1. Zip folder `heval-demo/` lalu unggah sebagai dataset baru bernama **heval-demo**.
2. Impor ketiga notebook di `notebooks/`. Untuk masing-masing: Accelerator *GPU T4 x2*, Internet *On*,
   **Add Input → heval-demo** (jangan sekaligus menambahkan dataset 75 screen).
   Gemma butuh secret `HF_TOKEN` seperti sebelumnya.
3. Jalankan seperti biasa: sel uji → hapus uji → sel utama → unduh `hasil_<model>.zip`.
   Perkiraan waktu per screen: Qwen ±3 menit, Gemma ±3 menit, Phi ±6 menit.

## 3. Agregasi dan penandaan (Mac)

Ekstrak ketiga `hasil_<model>.zip` ke folder `hasil_demo/`, lalu:

```bash
python3 proses_demo.py
open web/index.html
```

## 4. Web demo

- **Keputusan agregator**: kotak untuk heuristik dengan peluang ≥ ambang.
- **Semua temuan model**: kotak untuk setiap heuristik yang dilaporkan minimal satu konfigurasi.
- Klik heuristik untuk melihat suara 18 konfigurasi (grid 3 model × 6) dan temuan per elemen.
- Arahkan kursor ke kartu temuan atau ke kotak di gambar untuk menyorot pasangannya.

Folder `web/` bersifat statis dan bisa dibuka tanpa internet. Untuk dibagikan, unggah folder ini ke
Cloudflare Pages (`npx wrangler pages deploy web`) atau hosting statis lain.

## 5. Demo "live" dari Terminal (untuk seminar)

`proses_demo.py` juga menulis `hasil_demo.json`. Lalu:

```bash
python3 periksa.py --daftar                    # URL yang sudah diproses
python3 periksa.py https://github.com/         # atau tambahkan --cepat
```

Google Chrome terbuka ke URL itu. Setelah animasi pemindaian, hasil 18 konfigurasi diputar ulang
satu per satu: suara dan peluang agregator di panel kanan bergerak, dan kotak muncul di atas elemen
asli saat konfigurasi yang menemukannya "selesai". Halaman tetap bisa di-scroll; kotak ikut bergerak.
Setelah selesai, laporan PDF (screenshot bertanda, tabel H1–H10, temuan per heuristik, catatan
metode) disimpan di `laporan/` dan dibuka di tab baru. Klik heuristik di panel untuk melompat ke
elemennya. Tekan Enter di Terminal untuk menutup browser.

Catatan:
- Yang diputar adalah hasil dari Kaggle, bukan inferensi saat itu. Panel menuliskannya dengan jelas;
  sampaikan juga saat presentasi.
- Hanya URL di `--daftar` yang bisa dipakai. URL lain akan ditolak dengan pesan yang jelas.
- Kalau situs berubah sejak ditangkap, elemen dicari ulang lewat teksnya; kalau tidak ketemu, kotak
  memakai posisi saat ditangkap. Tangkap ulang halaman beberapa hari sebelum seminar.

## Memperbarui agregator setelah label final

Di folder paket agregator:

```bash
python3 ekspor_model_demo.py data/label_manusia_75_final.csv ../demo_heval/model_agregator.json
cd ../demo_heval && python3 proses_demo.py
```
