# FreeDubing 🎙️

Aplikasi desktop berbasis Python untuk melakukan dubbing otomatis (Text-to-Speech) menggunakan antarmuka modern yang dibangun dengan CustomTkinter. Mendukung berbagai penyedia AI seperti OpenAI, Google Gemini, dll.

## 🚀 Fitur

- Antarmuka Desktop Modern (CustomTkinter)
- Integrasi dengan AI Translator, Phraser, dan Dubber.
- Pengaturan Penyedia AI yang dapat disesuaikan (API Key & Model).
- Fitur caching video lokal untuk menghemat bandwidth.
- Ekstraksi video dari YouTube dengan dukungan `cookies.txt` (untuk 403 Forbidden).

## 🛠️ Prasyarat

- **Python 3.10+**
- **FFmpeg**: Dibutuhkan untuk memproses Audio & Video.
  - _Mac_: `brew install ffmpeg`
  - _Windows_: Unduh dari situs resmi atau menggunakan `winget install ffmpeg`

## 📦 Instalasi

1. **Clone repositori ini:**

   ```bash
   git clone https://github.com/prydmus/freedubbing.git
   cd freedubbing
   ```

2. **Buat Virtual Environment (Sangat disarankan):**

   ```bash
   python -m venv .venv
   source .venv/bin/activate  # Untuk Mac/Linux
   # .venv\Scripts\activate   # Untuk Windows
   ```

3. **Install dependencies:**

   ```bash
   pip install -r requirements.txt
   ```

4. **Konfigurasi Environment:**
   Beralih ke `.env.example` dan ubah namanya menjadi `.env`. Masukkan API Key Anda:
   ```bash
   cp .env.example .env
   ```

## 🎮 Cara Menjalankan

**Untuk Mac/Linux:**

```bash
python app.py
```

_(Atau jalankan `start_freedubing_mac.command` di Mac)_

**Untuk Windows:**

```bash
python app.py
```

## ⚙️ Konfigurasi Tambahan

- **Cookies YouTube**: Jika mengalami error 403 saat mengunduh dari YouTube menggunakan `yt-dlp`, Anda perlu mengekspor cookies YouTube Anda (format `cookies.txt` Netscape) ke root folder aplikasi ini dan mengarahkannya di menu **Settings -> General**.

## 📝 Lisensi

Proyek ini dilisensikan di bawah **MIT License**. Lihat file [LICENSE](LICENSE) untuk detail lengkap.
