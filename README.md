# Render Farm HororWRLX — GitHub Actions

Repo lokal ini **siap push** ke repo privat `araryanalendra88-arch/hororidx-render`.
Belum di-push: `gh` di mesin ini belum login (lihat BLOCKER di bawah).

## Arsitektur — istilahnya: GitHub Actions (cloud rendering)

- **GitHub Actions** adalah fitur CI/CD GitHub: otomatisasi build/test software.
  Di sini dipakai sebagai **render farm gratis** — tiap chapter di-render di
  server GitHub, bukan di komputer lokal. Istilah umumnya: *cloud rendering*
  (render di server orang lain).
- Runner: mesin **Ubuntu, 2 CPU** (`runs-on: ubuntu-latest`).
- Kuota: **2.000 menit/bulan gratis untuk repo privat** (di luar itu berbayar
  per menit). Satu chapter ±90 detik video biasanya makan beberapa menit runner.
- **Beda dari Simular Box:** Box adalah VPS sewaan berbayar per jam/kredit yang
  selalu bisa diakses seperti komputer sendiri. GitHub Actions adalah runner CI
  ephemeral — mesin baru tiap run, mati setelah job selesai, hasil diambil
  sebagai *artifact*. Actions = rute default skill HororWRLX; Box hanya cadangan.

## Isi repo

| File | Fungsi |
|---|---|
| `.github/workflows/render-chapter.yml` | Workflow `workflow_dispatch` (input: `staging_path`, `slug`, `chapter`). Steps: checkout → setup Python → apt install ffmpeg + libcairo → pip install `pycairo==1.29.2 Pillow` → jalankan `render_chapter.py` → upload mp4 sebagai artifact. |
| `render_chapter.py` | Renderer yang jalan DI DALAM Actions. Terima folder staging (gambar + tepat 1 audio chapter + `beatmap.json` opsional + subtitle `.srt`/`.txt` timing opsional), render internal 960×540 lalu upscale ke **1920×1080**, output `video-<slug>-ch<N>.mp4`. |
| `render_github.py` | Driver lokal: paketkan staging jadi tar ≤20MB (gambar di-downscale 1280×720 via Pillow), dispatch workflow via `gh workflow run`, tunggu (`gh run watch`), download artifact (`gh run download`). Berhenti dengan pesan jelas bila `gh` belum login. |

## Cara pakai

```bash
# 0) SEKALI saja, oleh user (interaktif, membuka browser):
gh auth login

# 1) Paketkan staging saja (tanpa dispatch) — cek ukuran tar:
python3 render_github.py <folder-staging> --slug kuchisake-osaka --chapter 1 --package-only

# 2) Produksi: commit isi folder staging ke repo ini di path
#    staging/<slug>-ch<N>/  (workflow membaca staging dari repo, karena
#    workflow_dispatch tidak bisa menerima upload file), lalu:
python3 render_github.py <folder-staging> --slug kuchisake-osaka --chapter 1
#    -> dispatch, watch, artifact mp4 terdownload ke hasil/
```

Format staging:

```
staging-kuchisake-osaka-ch1/
  01.jpg 02.jpg ...        # gambar scene, urut nama file
  audio.mp3                 # TEPAT 1 file audio chapter
  beatmap.json              # opsional: [{"image":"01.jpg","duration":8,"move":"dolly-in"}]
  subs.srt                  # opsional — ATAU subs.txt format "start|end|teks" per baris
```

## Kemampuan renderer Actions — JUJUR

- ✅ Zoompan dasar per scene: `dolly-in` (zoom in), `pull-back` (zoom out),
  `pan-left` / `pan-right` (crop bergerak). Tanpa beatmap: slow zoom bergantian.
- ✅ Subtitle burn-in dari `.srt`, atau `.txt` timing yang dikonversi ke `.srt`.
- ❌ **Glow lampu Cairo TIDAK ada di renderer ini.** pycairo + libcairo memang
  diinstal oleh workflow (sesuai setup skill, siap dipakai), tapi
  `render_chapter.py` versi ini belum menggambar glow OPERATOR_ADD di koordinat
  gambar dan belum ada parallax layer / menu 6 gerakan penuh seperti renderer
  hybrid lokal. Jangan klaim sebaliknya — glow & gerakan penuh tetap pekerjaan
  renderer hybrid, atau pengembangan lanjutan file ini.
- Output uji lokal (2026-12-05): staging 3 gambar preview Episode 1 + audio
  sine 10 detik → mp4 1920×1080, stream video+audio, durasi 10,00 detik,
  2,71 MB. Tar staging uji: 0,51 MB (≤20MB ✅).

## BLOCKER tersisa

1. **`gh auth login` perlu dilakukan user** (interaktif, tidak bisa diwakilkan;
   jangan mengarang/minta kredensial). Saat ini `gh auth status` =
   "You are not logged into any GitHub hosts", dan repo privat
   `araryanalendra88-arch/hororidx-render` tidak terlihat tanpa auth.
2. **File-file repo ini perlu di-push** ke `araryanalendra88-arch/hororidx-render`
   setelah login (termasuk commit folder staging per chapter sebelum dispatch).
