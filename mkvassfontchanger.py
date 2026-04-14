#!/usr/bin/env python3
"""
MKV Subtitle Font Changer (Fixed Version)
Multi-platform tool untuk mengubah font subtitle .ass dalam video MKV (softsub).
"""

import subprocess
import json
import os
import sys
import shutil
import tempfile
import argparse
import re
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed

class MKVSubtitleFontChanger:
    """
    Class utama untuk memproses subtitle .ass dalam container MKV.
    """
    
    def __init__(self, new_font: str, font_file: Optional[Path] = None,
                 keep_original: bool = False, verbose: bool = False,
                 ffmpeg_path: Optional[str] = None, ffprobe_path: Optional[str] = None):
        """
        Args:
            new_font: Nama font yang akan digunakan (contoh: "Arial", "Comic Sans MS")
            font_file: Path ke file font eksternal (.ttf, .otf, .ttc)
            keep_original: Simpan file .ass asli (sebelum modifikasi)
            verbose: Tampilkan output detail
            ffmpeg_path: Path ke executable ffmpeg (default: cari di PATH)
            ffprobe_path: Path ke executable ffprobe (default: satu direktori dengan ffmpeg atau PATH)
        """
        self.new_font = new_font
        self.font_file = Path(font_file) if font_file else None
        self.keep_original = keep_original
        self.verbose = verbose
        self.temp_dir = None

        # Resolve ffmpeg & ffprobe path
        self.ffmpeg_bin  = self._resolve_tool_path('ffmpeg',  ffmpeg_path,  None)
        self.ffprobe_bin = self._resolve_tool_path('ffprobe', ffprobe_path, ffmpeg_path)
        
        # Validasi font file jika disediakan
        if self.font_file:
            if not self.font_file.exists():
                raise FileNotFoundError(f"Font file tidak ditemukan: {self.font_file}")
            
            valid_extensions = {'.ttf', '.otf', '.ttc', '.woff', '.woff2', '.pfa', '.pfb'}
            if self.font_file.suffix.lower() not in valid_extensions:
                raise ValueError(f"Format font tidak didukung: {self.font_file.suffix}. "
                               f"Gunakan: {', '.join(valid_extensions)}")
            
            # Update font name dari file jika masih default
            if not new_font or new_font == "CustomFont":
                extracted_name = self._extract_font_name_from_file(self.font_file)
                self.new_font = extracted_name if extracted_name else self.font_file.stem
        
        # Validasi dependencies
        self._check_dependencies()
    
    def _resolve_tool_path(self, tool_name: str, explicit_path: Optional[str],
                           ffmpeg_path: Optional[str]) -> str:
        """
        Resolve path executable ffmpeg/ffprobe.
        Priority:
          1. explicit_path  (dari --ffmpeg-path / --ffprobe-path)
          2. Satu direktori dengan ffmpeg_path (khusus ffprobe)
          3. shutil.which (cari di PATH sistem)
        Returns string path yang akan dipakai saat memanggil subprocess.
        """
        if explicit_path:
            p = Path(explicit_path)
            if p.is_file():
                return str(p)
            # Mungkin hanya direktori diberikan, tambahkan nama tool
            candidate = p / tool_name
            if candidate.is_file():
                return str(candidate)
            # Coba dengan ekstensi .exe (Windows)
            candidate_exe = p / f"{tool_name}.exe"
            if candidate_exe.is_file():
                return str(candidate_exe)
            # Tetap pakai nilai yang diberikan, biarkan OS handle error-nya
            return str(p)

        # Untuk ffprobe: coba asumsi satu direktori dengan ffmpeg
        if tool_name == 'ffprobe' and ffmpeg_path:
            ffmpeg_p = Path(ffmpeg_path)
            ffmpeg_dir = ffmpeg_p.parent if ffmpeg_p.is_file() else ffmpeg_p
            for candidate_name in ['ffprobe', 'ffprobe.exe']:
                candidate = ffmpeg_dir / candidate_name
                if candidate.is_file():
                    return str(candidate)

        # Fallback ke PATH
        found = shutil.which(tool_name)
        if found:
            return found
        return tool_name  # biarkan subprocess raise error nanti

    def _check_dependencies(self):
        """Pastikan ffmpeg dan ffprobe dapat dieksekusi."""
        for tool, path in [('ffmpeg', self.ffmpeg_bin), ('ffprobe', self.ffprobe_bin)]:
            try:
                subprocess.run([path, '-version'], capture_output=True, check=True)
            except (FileNotFoundError, subprocess.CalledProcessError):
                raise RuntimeError(
                    f"{tool} tidak ditemukan atau tidak bisa dieksekusi: '{path}'. "
                    f"Gunakan --ffmpeg-path / --ffprobe-path untuk menentukan lokasinya."
                )
    
    def _log(self, message: str, level: str = "INFO"):
        """Logging sederhana."""
        if self.verbose or level == "ERROR" or level == "WARN":
            prefix = f"[{level}] " if level != "INFO" else ""
            print(f"{prefix}{message}", file=sys.stderr if level == "ERROR" else sys.stdout)
    
    def _extract_font_name_from_file(self, font_path: Path) -> Optional[str]:
        """
        Ekstrak nama font family dari file font.
        Menggunakan fc-scan (Linux/macOS) atau mencoba membaca metadata.
        """
        # Coba gunakan fc-scan (fontconfig) - tersedia di Linux/macOS
        if shutil.which('fc-scan'):
            try:
                cmd = ['fc-scan', '--format', '%{family[0]}', str(font_path)]
                result = subprocess.run(cmd, capture_output=True, text=True)
                if result.returncode == 0:
                    family_name = result.stdout.strip()
                    if family_name:
                        self._log(f"  Font family terdeteksi: '{family_name}'")
                        return family_name
            except Exception:
                pass
        
        # Untuk Windows atau fallback, coba gunakan Python untuk baca metadata
        try:
            # Coba gunakan fontTools jika terinstall
            from fontTools.ttLib import TTFont
            try:
                font = TTFont(str(font_path))
                name_table = font.get('name')
                if name_table:
                    for record in name_table.names:
                        if record.nameID == 1 and record.platformID == 3:  # Windows Unicode
                            family_name = record.string.decode('utf-16-be')
                            self._log(f"  Font family terdeteksi: '{family_name}'")
                            return family_name
                        elif record.nameID == 1:  # Font Family name
                            try:
                                family_name = record.string.decode('utf-8')
                                self._log(f"  Font family terdeteksi: '{family_name}'")
                                return family_name
                            except:
                                pass
            except:
                pass
        except ImportError:
            pass
        
        # Fallback: gunakan nama file tanpa ekstensi
        self._log(f"  ⚠ Tidak bisa membaca metadata font, menggunakan nama file: '{font_path.stem}'", "WARN")
        return font_path.stem
    
    def _validate_mkv(self, filepath: Path) -> bool:
        """Validasi bahwa file adalah MKV valid."""
        if not filepath.exists():
            self._log(f"File tidak ditemukan: {filepath}", "ERROR")
            return False
        
        if filepath.suffix.lower() != '.mkv':
            self._log(f"Bukan file MKV: {filepath}", "ERROR")
            return False
        
        # Cek dengan ffprobe
        try:
            cmd = [self.ffprobe_bin, '-v', 'quiet', str(filepath)]
            subprocess.run(cmd, check=True, capture_output=True)
            return True
        except subprocess.CalledProcessError:
            self._log(f"File MKV corrupt atau tidak bisa dibaca: {filepath}", "ERROR")
            return False
    
    def _get_subtitle_streams(self, mkv_path: Path) -> List[Dict]:
        """
        Mendapatkan informasi semua stream subtitle dari MKV.
        Returns list stream dengan indeks ABSOLUT dari ffprobe.
        Semua tags asli disimpan utuh untuk ditulis ulang ke output.
        """
        cmd = [
            self.ffprobe_bin, '-v', 'quiet',
            '-print_format', 'json',
            '-show_streams',
            str(mkv_path)  # Jangan filter -select_streams dulu
        ]
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            data = json.loads(result.stdout)
        except (subprocess.CalledProcessError, json.JSONDecodeError) as e:
            self._log(f"Gagal membaca stream: {e}", "ERROR")
            return []
        
        subtitle_streams = []
        sub_counter = 0

        for stream in data.get('streams', []):
            if stream.get('codec_type') == 'subtitle':
                codec = stream.get('codec_name', '').lower()
                
                if codec in ('ass', 'ssa', 'subrip', 'srt', 'webvtt', 'mov_text'):
                    tags = stream.get('tags', {})
                    
                    if self.verbose:
                        self._log(f"  [DEBUG] Stream index={stream['index']}, codec={codec}, "
                                  f"lang={tags.get('language', 'und')}, title={tags.get('title', '')}")
                    
                    subtitle_streams.append({
                        'index': stream['index'],       # Indeks absolut dari semua stream
                        'sub_index': sub_counter,       # Urutan subtitle saja (0, 1, 2, ...)
                        'codec': codec,
                        'language': tags.get('language', 'und'),
                        'title': tags.get('title', ''),
                        'tags': dict(tags),             # Seluruh tags asli disimpan utuh
                        'is_ass': codec in ('ass', 'ssa'),
                        'disposition': stream.get('disposition', {}),
                    })
                    sub_counter += 1
        
        return subtitle_streams
    
    def _extract_subtitle_stream(self, mkv_path: Path, stream_index: int, 
                                 output_path: Path, convert_to_ass: bool = True) -> bool:
        """
        Ekstrak satu stream subtitle ke file menggunakan indeks absolut.
        Args:
            stream_index: Indeks absolut stream (dari ffprobe)
            convert_to_ass: Jika True, paksa output ke format .ass
        """
        codec_param = ['-c:s', 'ass'] if convert_to_ass else ['-c:s', 'copy']
        
        # GUNAKAN INDEKS ABSOLUT: 0:s:{stream_index} BUKAN 0:s:N
        cmd = [
            self.ffmpeg_bin, '-i', str(mkv_path),
            '-map', f'0:{stream_index}',  # <-- PERBAIKAN: gunakan indeks absolut
            *codec_param,
            '-y',  # overwrite
            str(output_path)
        ]
        
        if self.verbose:
            self._log(f"  [DEBUG] Extract command: {' '.join(cmd)}")
        
        try:
            result = subprocess.run(cmd, capture_output=not self.verbose, check=True)
            return True
        except subprocess.CalledProcessError as e:
            self._log(f"Gagal ekstrak stream index {stream_index}: {e}", "ERROR")
            if self.verbose and e.stderr:
                error_msg = e.stderr.decode() if isinstance(e.stderr, bytes) else str(e.stderr)
                self._log(f"  [DEBUG] FFmpeg error: {error_msg[:500]}", "ERROR")
            return False
    
    def _extract_attachments(self, mkv_path: Path, output_dir: Path) -> List[Path]:
        """
        Ekstrak semua attachment (font, cover, dll) dari MKV.
        Returns list path file yang diekstrak (hanya non-font).
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        extracted_files = []
        
        # Cek attachment streams
        cmd_probe = [
            self.ffprobe_bin, '-v', 'quiet',
            '-print_format', 'json',
            '-show_streams',
            str(mkv_path)
        ]
        
        try:
            result = subprocess.run(cmd_probe, capture_output=True, text=True)
            data = json.loads(result.stdout)
            all_streams = data.get('streams', [])
        except:
            all_streams = []
        
        # Filter hanya attachment streams
        attachments = [s for s in all_streams if s.get('codec_type') == 'attachment']
        
        for att in attachments:
            idx = att['index']  # Indeks absolut
            tags = att.get('tags', {})
            filename = tags.get('filename', f'attachment_{idx}.bin')
            
            # Skip font attachments (nanti diganti dengan font baru)
            mime = tags.get('mimetype', '').lower()
            if 'font' in mime or 'ttf' in mime or 'otf' in mime:
                self._log(f"  Melewati font attachment: {filename}")
                continue
            
            # Ekstrak attachment non-font
            output_file = output_dir / filename
            cmd_extract = [
                self.ffmpeg_bin, '-i', str(mkv_path),
                '-map', f'0:{idx}',  # Gunakan indeks absolut
                '-c', 'copy',
                '-y', str(output_file)
            ]
            
            try:
                subprocess.run(cmd_extract, capture_output=True, check=True)
                extracted_files.append(output_file)
                self._log(f"  Attachment diekstrak: {filename}")
            except Exception as e:
                self._log(f"  Gagal ekstrak attachment {filename}: {e}", "WARN")
        
        return extracted_files
    
    def _modify_ass_font_comprehensive(self, ass_path: Path) -> bool:
        """
        Modifikasi SEMUA font di file .ass:
        - [V4+ Styles] dan [V4 Styles]: Fontname di definisi Style
        - [Events]: Tag {\\fnNamaFont} di dalam teks subtitle

        Format override block ASS: {...} berisi tag yang dipisah '\\'
        Contoh: {\\an8\\fnArial\\fs24\\c&H00FFFF&}
        Tag \\fn diikuti nama font hingga tag berikutnya (\\) atau penutup (}).
        """
        try:
            # Baca file dengan encoding detection
            content = None
            used_encoding = 'utf-8'
            
            for enc in ['utf-8', 'utf-16', 'cp1252', 'latin-1']:
                try:
                    with open(ass_path, 'r', encoding=enc) as f:
                        content = f.read()
                    used_encoding = enc
                    break
                except UnicodeDecodeError:
                    continue
            
            if content is None:
                self._log(f"  Gagal decode: {ass_path}", "ERROR")
                return False
            
            lines = content.splitlines()
            modified = False
            in_styles = False
            new_lines = []

            # Regex yang benar untuk tag \fn di dalam override block ASS.
            # Override block: {...} — tag dipisah oleh '\' atau '}'.
            # \fn diikuti nama font hingga '\' (tag berikutnya) atau '}' (tutup block).
            # Nama font TIDAK boleh mengandung '\' atau '}'.
            # Group 1: nama font lama (captured agar bisa dibandingkan di verbose)
            # Replacement: \fn + new_font, lalu \/ } dikembalikan via lookahead.
            #
            # Pattern: \\fn  lalu  capture nama font (apapun kecuali \\ dan })
            # Lookahead pastikan posisi setelah font adalah \\ atau } (tidak dikonsumsi).
            font_tag_pattern = re.compile(
                r'(?<=\\fn)([^\\}]*)',
                re.IGNORECASE
            )

            for line in lines:
                # === 1. Deteksi section Styles ===
                if line.strip() in ('[V4 Styles]', '[V4+ Styles]', '[V4.00 Styles]', '[V4.00+ Styles]'):
                    in_styles = True
                elif in_styles and line.startswith('['):
                    in_styles = False
                
                # === 2. Modifikasi definisi Style ===
                if in_styles and line.startswith('Style:'):
                    parts = line.split(',')
                    if len(parts) > 1:
                        old_font = parts[1]
                        parts[1] = self.new_font
                        line = ','.join(parts)
                        if old_font != self.new_font:
                            modified = True
                            if self.verbose:
                                self._log(f"    Style '{parts[0].replace('Style: ', '')}': "
                                          f"'{old_font}' -> '{self.new_font}'")
                
                # === 3. Modifikasi tag \fn di Events ===
                if line.startswith('Dialogue:') or line.startswith('Comment:'):
                    parts = line.split(',', 9)  # Max split 9 untuk dapat kolom Text
                    if len(parts) >= 10:
                        text_part = parts[9]

                        def replace_fn(match):
                            old = match.group(1)
                            if self.verbose and old != self.new_font:
                                self._log(f"    \\fn inline: '{old}' -> '{self.new_font}'")
                            return self.new_font

                        new_text = font_tag_pattern.sub(replace_fn, text_part)
                        
                        if new_text != text_part:
                            parts[9] = new_text
                            line = ','.join(parts)
                            modified = True
                
                new_lines.append(line)
            
            # Simpan jika ada perubahan
            if modified:
                with open(ass_path, 'w', encoding=used_encoding, newline='\r\n') as f:
                    f.write('\r\n'.join(new_lines))  # ASS spec: CRLF
                self._log(f"  ✓ Font diubah: {ass_path.name}")
                return True
            else:
                self._log(f"  - Tidak ada perubahan: {ass_path.name}")
                return False
                
        except Exception as e:
            self._log(f"  ✗ Error modifikasi {ass_path}: {e}", "ERROR")
            return False
    
    def _find_system_font(self, font_name: str) -> Optional[Path]:
        """
        Mencari file font di sistem berdasarkan nama.
        Jika font_file disediakan, prioritaskan file tersebut.
        """
        # Prioritaskan font file yang disediakan user
        if self.font_file and self.font_file.exists():
            return self.font_file
        
        # Cari di sistem
        font_paths = []
        
        if sys.platform == 'win32':
            font_dirs = [
                Path(os.environ.get('WINDIR', 'C:\\Windows')) / 'Fonts',
                Path(os.environ.get('LOCALAPPDATA', '')) / 'Microsoft' / 'Windows' / 'Fonts'
            ]
            extensions = ['.ttf', '.ttc', '.otf']
            
        elif sys.platform == 'darwin':
            font_dirs = [
                Path('/System/Library/Fonts'),
                Path('/Library/Fonts'),
                Path.home() / 'Library' / 'Fonts'
            ]
            extensions = ['.ttf', '.ttc', '.otf', '.dfont']
            
        else:
            font_dirs = [
                Path('/usr/share/fonts'),
                Path('/usr/local/share/fonts'),
                Path.home() / '.fonts',
                Path.home() / '.local' / 'share' / 'fonts'
            ]
            extensions = ['.ttf', '.ttc', '.otf', '.pfa', '.pfb']
        
        # Cari font berdasarkan nama (case-insensitive)
        for font_dir in font_dirs:
            if not font_dir.exists():
                continue
            
            for ext in extensions:
                # Coba exact match dulu
                exact_path = font_dir / f"{font_name}{ext}"
                if exact_path.exists():
                    return exact_path
                
                # Coba case-insensitive glob
                try:
                    for font_file in font_dir.glob(f"*{ext}"):
                        if font_file.stem.lower() == font_name.lower():
                            return font_file
                        
                        # Cek partial match (untuk font family)
                        if font_name.lower() in font_file.stem.lower():
                            font_paths.append(font_file)
                except:
                    pass
        
        return font_paths[0] if font_paths else None
    
    def _embed_font_to_mkv(self, mkv_path: Path, output_path: Path,
                           font_name: str, subtitle_items: List[Dict],
                           other_attachments: List[Path]) -> bool:
        """
        Mux ulang MKV dengan subtitle yang sudah dimodifikasi dan font yang ditentukan.
        Mempertahankan seluruh metadata: global, per-stream (video/audio/subtitle),
        chapter, dan disposition.

        Args:
            subtitle_items: List dict berisi {'file': Path, 'stream': dict stream asli}
        """
        # Cari font (prioritas: file user > system)
        font_path = self._find_system_font(font_name)

        # --- Susun daftar input ---
        # Input 0 = MKV asli
        # Input 1..N = file .ass hasil modifikasi
        # Input N+1.. = attachment non-font
        subtitle_files = [item['file'] for item in subtitle_items]

        cmd = [self.ffmpeg_bin, '-i', str(mkv_path)]
        for sub_file in subtitle_files:
            cmd.extend(['-i', str(sub_file)])
        for att_file in other_attachments:
            cmd.extend(['-i', str(att_file)])

        # --- Mapping stream ---
        cmd.extend(['-map', '0:v?'])   # Video (? = tidak error jika tidak ada)
        cmd.extend(['-map', '0:a?'])   # Audio
        # Subtitle: dari file .ass yang sudah dimodifikasi (bukan dari input 0)
        for i in range(len(subtitle_files)):
            cmd.extend(['-map', f'{i + 1}:s'])
        # Attachment non-font dari MKV asli
        offset = 1 + len(subtitle_files)
        for i in range(len(other_attachments)):
            cmd.extend(['-map', f'{offset + i}'])

        # --- Metadata global (judul container, dll) ---
        cmd.extend(['-map_metadata', '0'])

        # --- Chapter (PERBAIKAN: -map_chapters bukan -map 0:c?) ---
        cmd.extend(['-map_chapters', '0'])

        # --- Metadata per-stream video & audio dari input asli ---
        # Ini memastikan nama track, bahasa, dll tidak hilang
        cmd.extend(['-map_metadata:s:v', '0:s:v'])
        cmd.extend(['-map_metadata:s:a', '0:s:a'])

        # --- Metadata subtitle: tulis ulang dari tags asli stream ---
        for item in subtitle_items:
            stream      = item['stream']
            out_idx     = stream['sub_index']   # urutan output subtitle (0-based)
            orig_tags   = stream.get('tags', {})

            # Tulis semua tag asli kembali ke stream output
            for key, val in orig_tags.items():
                cmd.extend([f'-metadata:s:s:{out_idx}', f'{key}={val}'])

            # Pastikan language & title ada meskipun tags asli kosong
            if 'language' not in orig_tags and stream.get('language', 'und') != 'und':
                cmd.extend([f'-metadata:s:s:{out_idx}', f"language={stream['language']}"])
            if 'title' not in orig_tags and stream.get('title'):
                cmd.extend([f'-metadata:s:s:{out_idx}', f"title={stream['title']}"])

            # Disposition (forced, default, dll) — salin dari stream asli
            disposition = stream.get('disposition', {})
            active = [k for k, v in disposition.items() if v == 1]
            if active:
                cmd.extend([f'-disposition:s:s:{out_idx}', '+'.join(active)])

            if self.verbose:
                self._log(f"    [DEBUG] Sub track {out_idx}: tags={orig_tags}, "
                          f"disposition={active}")

        # --- Attach font baru ---
        if font_path and font_path.exists():
            cmd.extend(['-attach', str(font_path)])
            ext = font_path.suffix.lower()
            mime_map = {
                '.ttf':  'application/x-truetype-font',
                '.ttc':  'application/x-truetype-collection',
                '.otf':  'application/vnd.ms-opentype',
                '.woff': 'application/font-woff',
                '.woff2':'font/woff2',
                '.pfa':  'application/x-font',
                '.pfb':  'application/x-font',
            }
            mime_type = mime_map.get(ext, 'application/x-font')
            cmd.extend(['-metadata:s:t', f'mimetype={mime_type}'])
            cmd.extend(['-metadata:s:t', f'filename={font_path.name}'])

            if self.font_file:
                self._log(f"  ✓ Font eksternal di-embed: {font_path.name}")
            else:
                self._log(f"  ✓ Font sistem di-embed: {font_path}")
        else:
            if self.font_file:
                self._log(f"  ⚠ Font file tidak ditemukan: {self.font_file}", "WARN")
            else:
                self._log(f"  ⚠ Font '{font_name}' tidak ditemukan di sistem. "
                          "Subtitle akan menggunakan font default player.", "WARN")

        # --- Codec copy & output ---
        cmd.extend(['-c', 'copy'])
        cmd.extend(['-y', str(output_path)])

        if self.verbose:
            self._log(f"  [DEBUG] Mux command: {' '.join(str(x) for x in cmd)}")

        try:
            subprocess.run(cmd, capture_output=not self.verbose, check=True)
            return True
        except subprocess.CalledProcessError as e:
            self._log(f"Gagal mux MKV: {e}", "ERROR")
            if self.verbose and e.stderr:
                error_msg = e.stderr.decode() if isinstance(e.stderr, bytes) else str(e.stderr)
                self._log(f"  [DEBUG] FFmpeg error: {error_msg[:500]}", "ERROR")
            return False
    
    def process_single_file(self, input_path: Path, output_path: Optional[Path] = None) -> bool:
        """
        Proses satu file MKV.
        """
        input_path = Path(input_path)
        
        if not self._validate_mkv(input_path):
            return False
        
        if output_path is None:
            output_dir = input_path.parent / 'output'
            output_dir.mkdir(parents=True, exist_ok=True)
            output_path = output_dir / input_path.name   # Nama sama persis dengan input
        
        self._log(f"\n{'='*60}")
        self._log(f"Memproses: {input_path.name}")
        self._log(f"Output: {output_path.name}")
        self._log(f"Font target: '{self.new_font}'")
        if self.font_file:
            self._log(f"Font source: {self.font_file}")
        self._log(f"{'='*60}")
        
        # Buat temp directory
        with tempfile.TemporaryDirectory(prefix='mkv_sub_font_') as temp_dir:
            temp_path = Path(temp_dir)
            
            # 1. Cek subtitle streams
            self._log("🔍 Mendeteksi subtitle...")
            sub_streams = self._get_subtitle_streams(input_path)
            
            if not sub_streams:
                self._log("Tidak ada subtitle ditemukan, skip.", "WARN")
                return False
            
            self._log(f"  Ditemukan {len(sub_streams)} stream subtitle")
            
            # 2. Ekstrak semua subtitle
            self._log("📤 Mengekstrak subtitle...")
            extracted_subs = []
            
            for stream in sub_streams:
                lang = stream['language']
                idx = stream['index']  # Indeks absolut
                ext = '.ass'
                
                # Nama file: original_track{idx}_{lang}.ass
                sub_file = temp_path / f"{input_path.stem}_track{idx}_{lang}{ext}"
                
                self._log(f"  Mengekstrak track index {idx} [{lang}]...")
                
                if self._extract_subtitle_stream(input_path, idx, sub_file, convert_to_ass=True):
                    extracted_subs.append({
                        'file': sub_file,
                        'stream': stream
                    })
                    self._log(f"    ✓ Berhasil: {sub_file.name}")
                else:
                    self._log(f"    ✗ Gagal ekstrak track index {idx}", "ERROR")
            
            if not extracted_subs:
                self._log("Gagal mengekstrak semua subtitle", "ERROR")
                return False
            
            # 3. Backup asli jika diminta
            if self.keep_original:
                backup_dir = input_path.parent / f"{input_path.stem}_original_subs"
                backup_dir.mkdir(exist_ok=True)
                for item in extracted_subs:
                    shutil.copy(item['file'], backup_dir / item['file'].name)
                self._log(f"💾 Backup asli disimpan di: {backup_dir}")
            
            # 4. Modifikasi font di semua file .ass
            self._log(f"🔧 Mengubah font menjadi '{self.new_font}'...")

            for item in extracted_subs:
                self._modify_ass_font_comprehensive(item['file'])
                # Tetap gunakan file ini (berhasil dimodifikasi atau tidak)

            # 5. Ekstrak attachment non-font
            self._log("📎 Mengekstrak attachment non-font...")
            attach_dir = temp_path / 'attachments'
            other_attachments = self._extract_attachments(input_path, attach_dir)

            # 6. Mux ulang MKV
            self._log("📦 Membuat MKV baru dengan subtitle modifikasi...")

            if self._embed_font_to_mkv(input_path, output_path, self.new_font,
                                       extracted_subs, other_attachments):
                self._log(f"✅ Berhasil: {output_path}")
                return True
            else:
                self._log(f"❌ Gagal membuat MKV output", "ERROR")
                return False
    
    def process_batch(self, input_paths: List[Path], output_dir: Optional[Path] = None, 
                      suffix: str = "_new_font", max_workers: int = 4) -> Tuple[int, int]:
        """
        Proses batch multiple file MKV.
        
        Args:
            input_paths: List path file MKV
            output_dir: Direktori output (None = simpan di folder yang sama dengan input)
            suffix: Suffix untuk nama file output
            max_workers: Jumlah worker untuk parallel processing
        
        Returns:
            Tuple (success_count, fail_count)
        """
        success_count = 0
        fail_count = 0
        
        # Filter hanya file MKV yang valid
        valid_files = [p for p in input_paths if self._validate_mkv(p)]
        
        if not valid_files:
            self._log("Tidak ada file MKV valid untuk diproses.", "ERROR")
            return 0, len(input_paths)
        
        self._log(f"\n📁 Batch Processing: {len(valid_files)} file MKV")
        self._log(f"Font: '{self.new_font}'")
        if self.font_file:
            self._log(f"Font source: {self.font_file}")
        self._log(f"{'='*60}\n")
        
        # Gunakan ThreadPoolExecutor untuk parallel processing
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {}
            
            for input_path in valid_files:
                if output_dir:
                    output_dir.mkdir(parents=True, exist_ok=True)
                    output_path = output_dir / input_path.name   # Nama sama persis
                else:
                    default_out = input_path.parent / 'output'
                    default_out.mkdir(parents=True, exist_ok=True)
                    output_path = default_out / input_path.name  # Nama sama persis
                
                future = executor.submit(self.process_single_file, input_path, output_path)
                futures[future] = input_path
            
            for future in as_completed(futures):
                input_path = futures[future]
                try:
                    if future.result():
                        success_count += 1
                    else:
                        fail_count += 1
                except Exception as e:
                    self._log(f"Exception saat memproses {input_path}: {e}", "ERROR")
                    fail_count += 1
        
        return success_count, fail_count


def collect_mkv_files(path_input: str, recursive: bool) -> List[Path]:
    """
    Mengumpulkan file MKV dari berbagai tipe input.
    Support: file .mkv, folder, wildcard pattern.
    """
    collected = []
    path_obj = Path(path_input)
    
    # Case 1: Wildcard pattern (mengandung * atau ?)
    if '*' in path_input or '?' in path_input:
        parent = path_obj.parent if path_obj.parent != Path('.') else Path.cwd()
        pattern = path_obj.name
        
        # Hanya di parent folder (tidak rekursif untuk wildcard)
        for matched in parent.glob(pattern):
            if matched.is_file() and matched.suffix.lower() == '.mkv':
                collected.append(matched)
    
    # Case 2: Folder
    elif path_obj.is_dir():
        if recursive:
            # Rekursif: semua subfolder
            glob_pattern = '**/*.mkv'
        else:
            # Hanya root folder
            glob_pattern = '*.mkv'
        
        for mkv_file in path_obj.glob(glob_pattern):
            if mkv_file.is_file():
                collected.append(mkv_file)
    
    # Case 3: File spesifik
    elif path_obj.is_file():
        if path_obj.suffix.lower() == '.mkv':
            collected.append(path_obj)
    
    # Case 4: Path tidak valid
    else:
        print(f"⚠ Peringatan: '{path_input}' bukan file/folder yang valid", file=sys.stderr)
    
    return collected


def main():
    parser = argparse.ArgumentParser(
        description='MKV Subtitle Font Changer - Ubah font subtitle .ass dalam MKV (softsub)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Contoh penggunaan:
  # Menggunakan font sistem
  python mkv_font_changer.py -i video.mkv -f "Arial"
  
  # Menggunakan file font eksternal
  python mkv_font_changer.py -i video.mkv --font-file ./fonts/MyCustomFont.ttf
  
  # Menggunakan file font dengan nama kustom
  python mkv_font_changer.py -i video.mkv -f "My Font Name" --font-file ./custom.otf
  
  # Folder (semua MKV di folder, tidak rekursif)
  python mkv_font_changer.py -i /path/to/folder -f "Arial"
  
  # Folder rekursif (termasuk subfolder)
  python mkv_font_changer.py -i ./videos -r --font-file ./font.ttf
  
  # Multiple folder dan file
  python mkv_font_changer.py -i folder1 video.mkv folder2 -f "Arial"
  
  # Batch dengan output folder khusus
  python mkv_font_changer.py -i ./videos -r --font-file ./font.ttf -o ./output
  
  # Wildcard
  python mkv_font_changer.py -i "*.mkv" -f "Arial"
  
  # Verbose mode (untuk debugging)
  python mkv_font_changer.py -i video.mkv --font-file ./font.ttf -v

  # ffmpeg di lokasi kustom (ffprobe diasumsikan satu direktori)
  python mkv_font_changer.py -i video.mkv -f "Arial" --ffmpeg-path /opt/ffmpeg/bin/ffmpeg

  # ffmpeg dan ffprobe di lokasi berbeda
  python mkv_font_changer.py -i video.mkv -f "Arial" --ffmpeg-path /opt/ffmpeg/bin/ffmpeg --ffprobe-path /usr/bin/ffprobe
        """
    )
    
    parser.add_argument(
        '--input', '-i',
        nargs='+',
        required=True,
        help='Path file MKV, folder, atau wildcard (contoh: video.mkv, ./folder, "*.mkv")'
    )
    
    parser.add_argument(
        '--recursive', '-r',
        action='store_true',
        help='Proses subfolder secara rekursif (default: hanya root folder)'
    )
    
    # Font specification
    font_group = parser.add_argument_group('Font Options')
    font_group.add_argument(
        '--font', '-f',
        help='Nama font sistem yang akan digunakan (contoh: "Arial", "Comic Sans MS")'
    )
    
    font_group.add_argument(
        '--font-file',
        type=Path,
        help='Path ke file font eksternal (.ttf, .otf, .ttc, .woff, .woff2)'
    )

    # FFmpeg/FFprobe path
    ffmpeg_group = parser.add_argument_group('FFmpeg Options')
    ffmpeg_group.add_argument(
        '--ffmpeg-path',
        default=None,
        help='Path ke executable ffmpeg (default: cari di PATH sistem). '
             'Bisa berupa path ke file atau direktori.'
    )
    ffmpeg_group.add_argument(
        '--ffprobe-path',
        default=None,
        help='Path ke executable ffprobe (default: diasumsikan satu direktori dengan --ffmpeg-path, '
             'atau cari di PATH sistem).'
    )
    
    parser.add_argument(
        '--output-dir', '-o',
        type=Path,
        default=None,
        help='Direktori output (default: subfolder "output" di dalam direktori file input)'
    )
    
    parser.add_argument(
        '--suffix', '-s',
        default='_new_font',
        help='Suffix untuk nama file output (default: "_new_font")'
    )
    
    parser.add_argument(
        '--keep-original', '-k',
        action='store_true',
        help='Simpan file subtitle .ass asli (sebelum modifikasi)'
    )
    
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Tampilkan output detail untuk debugging'
    )
    
    parser.add_argument(
        '--workers', '-w',
        type=int,
        default=4,
        help='Jumlah worker untuk parallel processing (default: 4)'
    )
    
    args = parser.parse_args()
    
    # Validasi: harus pilih salah satu font source
    if not args.font and not args.font_file:
        parser.error("Harus menyertakan --font ATAU --font-file")
    
    # Tentukan font name
    if args.font:
        font_name = args.font
    else:
        # Akan diekstrak dari file nanti
        font_name = "CustomFont"
    
    # Kumpulkan semua file MKV
    input_files = []
    
    for item in args.input:
        files = collect_mkv_files(item, args.recursive)
        input_files.extend(files)
        
        if args.verbose:
            print(f"[DEBUG] '{item}' -> {len(files)} file MKV ditemukan")
    
    # Deduplikasi (gunakan dict untuk preserve order di Python 3.7+)
    input_files = list(dict.fromkeys(input_files))
    
    # Validasi
    if not input_files:
        print("❌ Tidak ada file MKV yang ditemukan untuk diproses.", file=sys.stderr)
        print("\nTips:", file=sys.stderr)
        print("  - Pastikan path yang dimasukkan benar", file=sys.stderr)
        print("  - Gunakan -r/--recursive untuk mencari di subfolder", file=sys.stderr)
        print("  - Contoh: python mkv_font_changer.py -i ./videos -r -f Arial", file=sys.stderr)
        sys.exit(1)
    
    print(f"\n📋 Ditemukan {len(input_files)} file MKV untuk diproses")
    if args.verbose:
        for f in input_files:
            print(f"  - {f}")
    
    # Inisialisasi changer dengan font file
    try:
        changer = MKVSubtitleFontChanger(
            new_font=font_name,
            font_file=args.font_file,
            keep_original=args.keep_original,
            verbose=args.verbose,
            ffmpeg_path=args.ffmpeg_path,
            ffprobe_path=args.ffprobe_path,
        )
    except (FileNotFoundError, ValueError, RuntimeError) as e:
        print(f"❌ Error: {e}", file=sys.stderr)
        sys.exit(1)
    
    # Proses
    if len(input_files) == 1 and not (args.recursive and args.output_dir):
        # Single file (tanpa preserve structure)
        output_path = None
        if args.output_dir:
            args.output_dir.mkdir(parents=True, exist_ok=True)
            output_path = args.output_dir / input_files[0].name   # Nama sama persis
        
        success = changer.process_single_file(input_files[0], output_path)
        if not success:
            sys.exit(1)
    else:
        # Batch processing
        if args.recursive and args.output_dir:
            # Buat mapping output path yang mempertahankan struktur folder
            success_count = 0
            fail_count = 0
            
            with ThreadPoolExecutor(max_workers=args.workers) as executor:
                futures = {}
                for input_file in input_files:
                    # Hitung relative path dari folder input
                    rel_path = input_file.parent.name if input_file.parent != Path.cwd() else ""
                    
                    if rel_path:
                        target_dir = args.output_dir / rel_path
                    else:
                        target_dir = args.output_dir
                    
                    target_dir.mkdir(parents=True, exist_ok=True)
                    output_path = target_dir / input_file.name   # Nama sama persis
                    
                    future = executor.submit(changer.process_single_file, input_file, output_path)
                    futures[future] = input_file
                
                for future in as_completed(futures):
                    input_file = futures[future]
                    try:
                        if future.result():
                            success_count += 1
                        else:
                            fail_count += 1
                    except Exception as e:
                        print(f"❌ Exception saat memproses {input_file}: {e}", file=sys.stderr)
                        fail_count += 1
            
        else:
            # Non-preserve: semua output di folder yang sama (atau output_dir)
            success_count, fail_count = changer.process_batch(
                input_paths=input_files,
                output_dir=args.output_dir,
                suffix=args.suffix,
                max_workers=args.workers
            )
        
        # Tampilkan ringkasan
        print(f"\n{'='*60}")
        print(f"📊 Ringkasan Akhir:")
        print(f"  ✅ Berhasil: {success_count} file")
        print(f"  ❌ Gagal: {fail_count} file")
        print(f"  📁 Total: {len(input_files)} file")
        
        if args.output_dir:
            print(f"  📂 Output disimpan di: {args.output_dir.absolute()}")
        print(f"{'='*60}")
        
        if fail_count > 0:
            sys.exit(1)


if __name__ == '__main__':
    main()
