# MKV ASS Font Changer

Tool command-line lintas platform untuk mengganti font subtitle di dalam file video **MKV** (softsub) — tanpa melakukan re-encode video maupun audio.

Tool ini menarget subtitle **ASS/SSA** dan menulis ulang font di **dua tempat sekaligus**:
- `[V4+ Styles]` / `[V4 Styles]` — baris definisi `Style:`
- `[Events]` — tag override inline seperti `{\fnTimes New Roman\fs24}`

> Berjalan di **Windows**, **macOS**, dan **Linux**.

---

## Daftar Isi

- [Fitur](#fitur)
- [Persyaratan](#persyaratan)
- [Instalasi](#instalasi)
- [Cara Penggunaan](#cara-penggunaan)
  - [Contoh Dasar](#contoh-dasar)
  - [Semua Argumen](#semua-argumen)
- [Cara Kerja](#cara-kerja)
- [Prioritas Sumber Font](#prioritas-sumber-font)
- [Perilaku Direktori Output](#perilaku-direktori-output)
- [Resolusi Path FFmpeg](#resolusi-path-ffmpeg)
- [Format Subtitle yang Didukung](#format-subtitle-yang-didukung)
- [Format Font yang Didukung](#format-font-yang-didukung)
- [Catatan & Keterbatasan](#catatan--keterbatasan)
- [Lisensi](#lisensi)

---

## Fitur

- **Mengganti font di definisi Style maupun tag inline `\fn`** — sebagian besar tool lain hanya menangani salah satunya
- **Menyematkan file font** ke dalam MKV hasil sebagai attachment agar subtitle tampil benar di semua player
- Menerima **nama font sistem** (`-f "Arial"`) maupun **file font eksternal** (`--font-file ./MyFont.ttf`)
- Mendeteksi otomatis nama font family dari metadata `.ttf`/`.otf` (via `fc-scan` atau `fontTools`)
- **Pemrosesan batch** dengan worker paralel (`--workers`)
- **Scan folder rekursif** (`--recursive`)
- Mendukung pola **wildcard** sebagai input (`"*.mkv"`)
- **Path ffmpeg/ffprobe kustom** — berguna saat tidak ada di `PATH` (misalnya build portabel, Windows)
- Mempertahankan semua stream asli (video, audio, chapter, attachment bukan-font) dengan `-c copy` — tidak ada penurunan kualitas
- Menangani beberapa track subtitle per file (semua bahasa)
- Deteksi encoding otomatis untuk file `.ass` (UTF-8, UTF-16, CP1252, Latin-1)
- Output default masuk ke subfolder `output/` di samping file sumber — file asli tidak pernah ditimpa

---

## Persyaratan

| Dependensi | Keterangan |
|---|---|
| **Python 3.7+** | Menggunakan `pathlib`, `concurrent.futures` |
| **ffmpeg** | Harus menyertakan `ffprobe`. Unduh dari [ffmpeg.org](https://ffmpeg.org/download.html) |
| **fontTools** *(opsional)* | Digunakan untuk membaca nama font family dari `.ttf`/`.otf` di Windows. Install dengan `pip install fonttools` |
| **fc-scan** *(opsional)* | Bagian dari `fontconfig` di Linux/macOS. Alternatif fontTools untuk deteksi nama font |

---

## Instalasi

Tidak perlu instalasi paket khusus. Cukup clone atau unduh script-nya:

```bash
git clone https://github.com/your-username/mkv-ass-font-changer.git
cd mkv-ass-font-changer
```

Opsional, install `fontTools` untuk deteksi nama font yang lebih akurat:

```bash
pip install fonttools
```

Pastikan `ffmpeg` dan `ffprobe` dapat diakses. Verifikasi dengan:

```bash
ffmpeg -version
ffprobe -version
```

---

## Cara Penggunaan

```
python mkvassfontchanger.py -i <input> [opsi]
```

### Contoh Dasar

**Ganti font menggunakan nama font sistem:**
```bash
python mkvassfontchanger.py -i video.mkv -f "Arial"
```

**Ganti font menggunakan file font eksternal:**
```bash
python mkvassfontchanger.py -i video.mkv --font-file ./fonts/MyFont.ttf
```

**Gunakan file font tapi timpa nama yang ditulis ke subtitle:**
```bash
python mkvassfontchanger.py -i video.mkv -f "Nama Font Saya" --font-file ./fonts/custom.otf
```

**Proses semua file MKV dalam sebuah folder:**
```bash
python mkvassfontchanger.py -i ./videos -f "Arial"
```

**Proses secara rekursif termasuk subfolder:**
```bash
python mkvassfontchanger.py -i ./videos -r --font-file ./fonts/MyFont.ttf
```

**Tentukan direktori output kustom:**
```bash
python mkvassfontchanger.py -i ./videos -r -f "Arial" -o ./hasil
```

**Proses beberapa input sekaligus (file, folder, wildcard):**
```bash
python mkvassfontchanger.py -i folder1 video.mkv "season2/*.mkv" -f "Arial"
```

**Gunakan ffmpeg dari path kustom (ffprobe otomatis terdeteksi di direktori yang sama):**
```bash
python mkvassfontchanger.py -i video.mkv -f "Arial" --ffmpeg-path /opt/ffmpeg/bin/ffmpeg
```

**Tentukan path ffmpeg dan ffprobe secara terpisah:**
```bash
python mkvassfontchanger.py -i video.mkv -f "Arial" \
  --ffmpeg-path /opt/ffmpeg/bin/ffmpeg \
  --ffprobe-path /usr/bin/ffprobe
```

**Simpan file `.ass` asli sebagai backup:**
```bash
python mkvassfontchanger.py -i video.mkv -f "Arial" --keep-original
```

**Mode verbose (berguna untuk debugging):**
```bash
python mkvassfontchanger.py -i video.mkv --font-file ./font.ttf -v
```

---

### Semua Argumen

```
python mkvassfontchanger.py --input INPUT [INPUT ...] [--recursive]
                            [--font FONT] [--font-file FONT_FILE]
                            [--ffmpeg-path FFMPEG_PATH]
                            [--ffprobe-path FFPROBE_PATH]
                            [--output-dir OUTPUT_DIR] [--suffix SUFFIX]
                            [--keep-original] [--verbose] [--workers WORKERS]
```

| Argumen | Singkat | Default | Keterangan |
|---|---|---|---|
| `--input` | `-i` | *(wajib)* | Satu atau lebih file MKV, folder, atau pola wildcard |
| `--recursive` | `-r` | `False` | Scan subfolder secara rekursif saat input berupa direktori |
| `--font` | `-f` | — | Nama font sistem yang akan digunakan (misal: `"Arial"`, `"Comic Sans MS"`) |
| `--font-file` | | — | Path ke file font eksternal (`.ttf`, `.otf`, `.ttc`, `.woff`, `.woff2`) |
| `--ffmpeg-path` | | `ffmpeg` di PATH | Path ke executable ffmpeg atau direktori induknya |
| `--ffprobe-path` | | Satu direktori dengan ffmpeg | Path ke executable ffprobe atau direktori induknya |
| `--output-dir` | `-o` | `<direktori_input>/output` | Direktori tempat file MKV hasil disimpan |
| `--suffix` | `-s` | `_new_font` | Suffix yang ditambahkan ke nama file output |
| `--keep-original` | `-k` | `False` | Simpan file `.ass` asli sebelum dimodifikasi |
| `--verbose` | `-v` | `False` | Tampilkan output debug secara detail |
| `--workers` | `-w` | `4` | Jumlah worker paralel untuk pemrosesan batch |

> **Catatan:** Minimal salah satu dari `--font` atau `--font-file` harus disertakan.

---

## Cara Kerja

Untuk setiap file MKV, tool menjalankan pipeline berikut:

```
MKV Input
  │
  ├─ 1. Deteksi stream subtitle (ffprobe, indeks stream absolut)
  │
  ├─ 2. Ekstrak setiap stream subtitle ke file .ass sementara (ffmpeg -c:s ass)
  │       └─ SRT / WebVTT / MOV text dikonversi otomatis ke ASS
  │
  ├─ 3. [Opsional] Backup file .ass asli jika --keep-original aktif
  │
  ├─ 4. Modifikasi font di setiap file .ass
  │       ├─ [V4+ Styles] → ganti field Fontname di setiap baris Style:
  │       └─ [Events]     → ganti tag override inline \fn<NamaFont>
  │
  ├─ 5. Ekstrak attachment bukan-font dari MKV asli
  │
  └─ 6. Remux menjadi MKV baru (ffmpeg -c copy)
          ├─ Stream video + audio asli (tanpa re-encode)
          ├─ Stream subtitle yang sudah dimodifikasi
          ├─ Attachment bukan-font dari file asli
          └─ File font baru disematkan sebagai attachment
```

### Mengapa tag `\fn` inline penting

Subtitle ASS memperbolehkan penggantian style di tengah baris menggunakan tag dalam blok `{}`, contohnya:

```
Dialogue: 0,0:01:00.00,0:01:05.00,Default,,0,0,0,,{\fnTimes New Roman\fs28}Halo dunia
```

Tool yang hanya mengganti bagian `[Styles]` akan membiarkan tag inline ini tidak tersentuh, sehingga player tetap merender font lama untuk baris tersebut. Tool ini menuliskan ulang keduanya dengan benar.

Regex yang digunakan (`(?<=\\fn)([^\\}]*)`) memakai **lookbehind** sehingga hanya bagian nama font yang diganti, seluruh tag di sekitarnya tetap utuh:

```
Sebelum: {\an8\fnTimes New Roman\fs24\c&H00FFFF&}
Sesudah: {\an8\fnArial\fs24\c&H00FFFF&}
```

---

## Prioritas Sumber Font

Saat menentukan font yang akan disematkan ke MKV hasil:

1. **`--font-file`** — file yang kamu berikan selalu digunakan terlebih dahulu
2. **Pencarian font sistem** — jika hanya `--font` yang diberikan, tool mencari di direktori font sistem yang umum:
   - **Windows:** `%WINDIR%\Fonts`, `%LOCALAPPDATA%\Microsoft\Windows\Fonts`
   - **macOS:** `/System/Library/Fonts`, `/Library/Fonts`, `~/Library/Fonts`
   - **Linux:** `/usr/share/fonts`, `/usr/local/share/fonts`, `~/.fonts`, `~/.local/share/fonts`
3. Jika font tidak ditemukan di sistem, nama font di subtitle tetap diganti — namun tidak ada font yang disematkan. Player akan menggunakan font default-nya.

---

## Perilaku Direktori Output

| Skenario | Lokasi output |
|---|---|
| Tanpa `--output-dir` | `<direktori_file_input>/output/<namafile>_new_font.mkv` |
| `--output-dir ./hasil` | `./hasil/<namafile>_new_font.mkv` |
| `--output-dir ./hasil` + `--recursive` | `./hasil/<subfolder>/<namafile>_new_font.mkv` (struktur folder dipertahankan) |
| `--suffix _fixed` kustom | `<output_dir>/<namafile>_fixed.mkv` |

Subfolder `output/` dibuat otomatis jika belum ada. **File asli tidak pernah dimodifikasi.**

---

## Resolusi Path FFmpeg

Argumen `--ffmpeg-path` menerima **path lengkap ke executable** maupun **path direktori**:

```bash
# Path lengkap ke executable
--ffmpeg-path /opt/ffmpeg/bin/ffmpeg

# Direktori yang berisi ffmpeg (dan ffprobe)
--ffmpeg-path /opt/ffmpeg/bin/
```

Prioritas resolusi `ffprobe`:
1. `--ffprobe-path` (jika diberikan secara eksplisit)
2. Direktori yang sama dengan `--ffmpeg-path`
3. `PATH` sistem

Ini memudahkan penggunaan build FFmpeg portabel/standalone di platform manapun tanpa harus menambahkannya ke `PATH`.

---

## Format Subtitle yang Didukung

Codec subtitle berikut dideteksi dan diproses:

| Codec | Keterangan |
|---|---|
| `ass` / `ssa` | Diproses langsung |
| `subrip` / `srt` | Dikonversi otomatis ke ASS via ffmpeg |
| `webvtt` | Dikonversi otomatis ke ASS via ffmpeg |
| `mov_text` | Dikonversi otomatis ke ASS via ffmpeg |

Semua track subtitle dalam file (misalnya berbagai bahasa) diproses dalam satu kali jalankan.

---

## Format Font yang Didukung

| Ekstensi | Keterangan |
|---|---|
| `.ttf` | TrueType Font |
| `.otf` | OpenType Font |
| `.ttc` | TrueType Collection |
| `.woff` | Web Open Font Format |
| `.woff2` | Web Open Font Format 2 |
| `.pfa` / `.pfb` | PostScript Type 1 Font |

---

## Catatan & Keterbatasan

- **Hanya MKV (softsub)** yang didukung. Subtitle yang sudah terbakar ke video (hardcoded) tidak dapat diubah tanpa re-encode.
- Track subtitle bitmap seperti **PGS / VOBSUB / DVDSUB** dilewati karena tidak menggunakan font teks.
- Tool ini menggunakan `-c copy` di seluruh proses — kualitas video dan audio **tidak pernah terpengaruh**.
- Pemrosesan batch menggunakan `ThreadPoolExecutor`. Setiap worker menjalankan proses `ffmpeg` tersendiri. Atur `--workers 1` jika mengalami masalah di perangkat dengan spesifikasi rendah.
- Jika `fontTools` tidak terinstall dan `fc-scan` tidak tersedia (umum di Windows), tool akan menggunakan **nama file font** (tanpa ekstensi) sebagai nama font family. Install `fontTools` (`pip install fonttools`) untuk deteksi nama font yang lebih akurat.
- File ASS ditulis dengan **line ending CRLF** sesuai spesifikasi format ASS.

---

## Lisensi

Lisensi MIT. Lihat [LICENSE](LICENSE) untuk detailnya.
