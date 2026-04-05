# Codex Audit

## Tujuan
Dokumen ini adalah rencana perbaikan untuk FreeDubing berdasarkan audit kode. Fokus utama:

- memperbaiki bug yang membuat pipeline gagal jalan,
- menyelaraskan perilaku UI dengan backend,
- membersihkan artefak dan kode yang tidak seharusnya ada,
- menaikkan kualitas maintainability agar fitur berikutnya tidak terus menambah regresi.

## Ringkasan Prioritas

### P0 - Harus diperbaiki dulu

1. `DubbingCore` tidak menerima `ConfigManager` saat diinisialisasi.
2. Proses stitching audio TTS menulis ke `null`, bukan ke file hasil.

### P1 - Perilaku salah / fitur bohong

1. `get_media_duration()` rusak karena `os` tidak di-import.
2. `auto_cleanup` tersimpan di settings tetapi diabaikan pipeline.
3. `output_dir` di settings tidak tersinkron ke runtime.
4. Home page preview video gagal bila `yt_dlp` module tidak terpasang.

### P2 - Kualitas dan integrasi

1. Validasi provider menyimpan config sebelum koneksi tervalidasi.
2. Dukungan multi-provider belum konsisten antara UI dan runtime.
3. Error handling terlalu banyak menelan exception tanpa sinyal yang jelas.

## Rencana Perbaikan

## 1. Perbaiki inisialisasi config pada pipeline

### Masalah
`App` membuat `DubbingCore` tanpa `config_manager`, tetapi `DubbingCore.process_video()` memanggil `self.config_manager.load()`.

### Dampak
Pipeline bisa gagal sejak awal saat user menekan tombol mulai.

### Perbaikan

#### Aksi
- Ubah inisialisasi `DubbingCore` agar selalu menerima `self.config_manager`.
- Pastikan `DubbingCore` tidak punya mode separuh aktif tanpa config.
- Tambahkan guard eksplisit jika `config_manager` tidak ada, dengan error yang jelas.

#### Implementasi yang diharapkan
- Di `app.py`, buat:
  - `self.core = DubbingCore(update_callback=self.handle_core_update, config_manager=self.config_manager)`
- Di `dubbing_core.py`:
  - saat mulai `process_video()`, reload config dari `self.config_manager`,
  - refresh `self.config`,
  - refresh `self.output_dir` dan `self.temp_base_dir` setelah config dibaca.

#### Hasil yang diinginkan
- Pipeline selalu memakai config terbaru.
- Tidak ada lagi `NoneType` untuk `config_manager`.

## 2. Perbaiki stitching audio TTS

### Masalah
Tahap concat audio tidak pernah menghasilkan `stitched_dub.mp3` karena command FFmpeg memakai output `null`.

### Dampak
Tahap finalisasi audio dan merge video akan gagal.

### Perbaikan

#### Aksi
- Ubah command concat agar menulis benar ke `stitched_dub.mp3`.
- Cek return code FFmpeg, jangan abaikan hasil subprocess.
- Jika concat gagal, log stderr dan hentikan proses dengan exception yang jelas.

#### Implementasi yang diharapkan
- Di `modules/tts_engine.py`, ubah command concat menjadi output file nyata.
- Contoh pendekatan:
  - input: `concat_list.txt`
  - output: `stitched_dub.mp3`
  - validasi: `os.path.exists(stitched_audio)` setelah subprocess selesai

#### Hasil yang diinginkan
- File stitched audio benar-benar terbentuk.
- Tahap `final_dub.mp3` dan merger dapat berjalan.

## 3. Perbaiki helper durasi media

### Masalah
`utils/helpers.py` memakai `os.path.exists` tanpa `import os`.

### Dampak
Perhitungan durasi audio/video bisa diam-diam kembali `0.0`, lalu merusak chunking transcriber, fitting TTS, dan merger.

### Perbaikan

#### Aksi
- Tambahkan `import os`.
- Jangan swallow seluruh exception tanpa log.
- Jika FFmpeg gagal, log penyebab minimal ke logger/debug.

#### Implementasi yang diharapkan
- `get_media_duration()`:
  - import `os`,
  - cek keberadaan file dengan benar,
  - jika `subprocess.run()` gagal atau regex durasi tidak ketemu, kembalikan `0.0` dengan log peringatan.

#### Hasil yang diinginkan
- Semua komponen yang butuh durasi mendapat nilai yang konsisten.
- Bug durasi tidak lagi tersembunyi.

## 4. Sinkronkan settings dengan runtime

### Masalah
Beberapa setting tersimpan di config, tetapi runtime tidak menggunakannya secara konsisten.

### Yang terdampak
- `output_dir`
- `auto_cleanup`
- `use_video_cache`

### Perbaikan

#### Aksi
- Saat `process_video()` dimulai, reload config dan rebuild path runtime.
- Jangan hanya membaca `output_dir` di constructor `DubbingCore`.
- Terapkan `auto_cleanup` sebagai kondisi nyata sebelum cleanup temp files.

#### Implementasi yang diharapkan
- Di awal `process_video()`:
  - `self.config = self.config_manager.load()`
  - `self.output_dir = Path(self.config["output_dir"])`
  - `self.temp_base_dir = self.output_dir / ".temp"`
  - pastikan direktori dibuat ulang bila perlu
- Di bagian cleanup:
  - hanya jalan jika `self.config.get("auto_cleanup", True)` bernilai `True`

#### Hasil yang diinginkan
- User tidak perlu restart app hanya untuk mengganti folder output.
- Toggle cleanup di settings benar-benar bekerja.

## 5. Perbaiki fetch metadata video di Home page

### Masalah
Home page hard-depend pada `yt_dlp` Python module, padahal backend downloader sudah punya fallback CLI.

### Dampak
Preview video gagal, tombol start bisa tetap disabled, walau backend sebenarnya mungkin masih mampu download.

### Perbaikan

#### Aksi
- Refactor `HomePage._fetch_video_info()` agar memakai utility yang sama dengan downloader.
- Gunakan fallback:
  - prioritas 1: `yt_dlp` module,
  - prioritas 2: `yt-dlp --dump-json`
- Kalau thumbnail gagal, jangan blok start button selama metadata inti berhasil didapat.

#### Implementasi yang diharapkan
- Buat helper shared untuk mengambil info video, jangan duplikasi logic di UI dan downloader.
- Pastikan error message menjelaskan apakah masalah ada di metadata fetch, dependency, atau network.

#### Hasil yang diinginkan
- Preview tidak rapuh terhadap cara instalasi `yt-dlp`.
- UI dan pipeline memakai strategi dependency yang sama.

## 6. Perbaiki alur validasi provider

### Masalah
Config provider disimpan dulu, lalu divalidasi belakangan.

### Dampak
UI bisa menyimpan konfigurasi salah dan menampilkan hasil yang membingungkan.

### Perbaikan

#### Aksi
- Ubah alur menjadi:
  - ambil input,
  - validasi koneksi,
  - jika sukses baru simpan config.
- Kalau validasi gagal, jangan persist config.

#### Implementasi yang diharapkan
- `AIProviderCard.validate_and_save()` memindahkan `self.on_validate(...)` ke jalur sukses.
- Status card harus membedakan:
  - belum diisi,
  - tersimpan dan valid,
  - input ada tapi gagal konek.

#### Hasil yang diinginkan
- Settings jadi dapat dipercaya.
- User tidak menyimpan endpoint/API key/model yang rusak secara tidak sengaja.

## 7. Rapikan dukungan multi-provider

### Masalah
UI settings dan status page masih mengasumsikan semua provider bisa dipanggil via OpenAI SDK, padahal runtime punya perlakuan khusus untuk Gemini.

### Dampak
Fitur “multi-provider” terlihat ada, tapi sebenarnya belum stabil end-to-end.

### Perbaikan

#### Aksi
- Definisikan adapter/provider abstraction yang jelas:
  - translator provider,
  - phraser provider,
  - dubber provider.
- Pisahkan provider:
  - OpenAI-compatible,
  - Gemini-native,
  - provider lain yang memang belum didukung penuh.
- Di UI, tampilkan hanya provider yang benar-benar didukung untuk role tertentu.

#### Implementasi yang diharapkan
- Hindari memakai OpenAI SDK sebagai validator universal.
- Buat fungsi validasi per provider.
- Untuk provider yang belum didukung penuh, tandai eksplisit sebagai unsupported atau experimental.

#### Hasil yang diinginkan
- Tidak ada mismatch antara “bisa dipilih” dan “benar-benar bisa dipakai”.

## 8. Bersihkan artefak dan file sensitif

### Masalah
Workspace masih berisi file runtime dan file sensitif.

### Yang harus dibersihkan
- `cookies.txt`
- `output/session_*`
- `__pycache__/`
- `.DS_Store`

### Perbaikan

#### Aksi
- Hapus artefak runtime dari workspace distribusi.
- Tambahkan `.gitignore` jika repo akan dimasukkan ke version control.
- Untuk cookies:
  - jangan ship file nyata,
  - sediakan contoh atau instruksi pemilihan file dari Settings.

#### Hasil yang diinginkan
- Source tree hanya berisi source dan asset yang memang diperlukan aplikasi.
- Risiko kebocoran data turun.

## 9. Tingkatkan error handling

### Masalah
Banyak error ditelan atau dipadatkan terlalu agresif.

### Dampak
Debugging jadi mahal dan regresi sulit dilacak.

### Perbaikan

#### Aksi
- Semua subprocess FFmpeg/yt-dlp penting harus dicek `returncode`-nya.
- Jangan pakai `except Exception: pass` untuk jalur inti.
- Tampilkan pesan user-friendly ke UI, tapi log teknis lengkap ke file log.

#### Implementasi yang diharapkan
- Standarkan pola:
  - log command,
  - cek exit code,
  - potong stderr seperlunya untuk UI,
  - simpan detail penuh di session log.

#### Hasil yang diinginkan
- Saat gagal, penyebab bisa dilihat cepat.
- Tim tidak perlu menebak-nebak bug dari gejala UI saja.

## 10. Refactor yang disarankan setelah bug utama selesai

### Tahap lanjutan
- Satukan logic akses config dan path runtime.
- Ekstrak service untuk:
  - metadata video,
  - provider validation,
  - file cleanup,
  - media probing.
- Kurangi import lokal yang tidak perlu dan utility yang tidak lagi dipakai.
- Tambahkan test minimal untuk alur kritis.

## Saran Urutan Eksekusi

1. Perbaiki `config_manager` pada `DubbingCore`.
2. Perbaiki concat output di TTS.
3. Perbaiki `get_media_duration()`.
4. Sinkronkan runtime config (`output_dir`, `auto_cleanup`, `use_video_cache`).
5. Perbaiki metadata fetch di Home page.
6. Benahi validasi provider.
7. Rapikan dukungan multi-provider.
8. Bersihkan artefak runtime dan file sensitif.
9. Baru lanjut refactor dan penambahan test.

## Kriteria Selesai

Perbaikan dianggap selesai jika semua poin berikut terpenuhi:

- proses dubbing dapat dimulai tanpa crash,
- TTS menghasilkan track akhir yang benar dan video final berhasil dibuat,
- perubahan folder output langsung dipakai tanpa restart,
- toggle `auto_cleanup` benar-benar memengaruhi cleanup,
- Home page tetap bisa fetch metadata tanpa `yt_dlp` module jika CLI tersedia,
- validasi provider tidak menyimpan config invalid,
- workspace distribusi bersih dari cookies nyata, output runtime, cache Python, dan file sistem.

## Catatan untuk Antigravity

Masalah terbesar di codebase ini bukan syntax, tetapi ketidaksinkronan antara UI, config, dan runtime pipeline. Jadi perbaikan yang dibutuhkan bukan patch kosmetik, melainkan penyelarasan kontrak antar layer:

- Settings harus benar-benar mengontrol runtime.
- UI tidak boleh mengiklankan provider atau fitur yang backend belum dukung penuh.
- Pipeline media harus fail-fast dengan error yang jelas, bukan fallback diam-diam.
