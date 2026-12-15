<div align="center">

# Studify

**Study planner all-in-one: jadwal, tugas, dan timer fokus dalam satu aplikasi desktop.**

</div>

<!-- Tambahkan screenshot aplikasi di sini, contoh:
<p align="center"><img src="docs/screenshot.png" alt="Tampilan Studify" width="800"></p>
-->

---

## ✨ Kenapa Studify?

Belajar jadi lebih teratur kalau jadwal, deadline, dan waktu fokus ada di satu tempat.
Studify membantu kamu merencanakan, mengingatkan, lalu menunjukkan seberapa banyak
waktu belajar yang sudah kamu kumpulkan. Semua data tersimpan **lokal** di komputermu.

## 🚀 Fitur

| | Fitur | Keterangan |
|---|---|---|
| 🔐 | **Akun lokal** | Daftar dan login, data tiap pengguna terpisah |
| 📅 | **Kalender** | Lihat kegiatan per tanggal, tambah jadwal belajar dan tugas |
| ⏰ | **Pengingat** | Notifikasi sebelum jadwal atau deadline (15 menit sampai 1 hari sebelumnya) |
| 🍅 | **Timer Pomodoro** | 25 menit fokus + 5 menit istirahat otomatis, hingga 4 sesi |
| ⏱️ | **Timer Fleksibel** | Atur durasi sendiri (1–600 menit) |
| 🪟 | **Timer di latar belakang** | Pop-up timer kecil saat di menu lain, atau jendela terpisah saat di-minimize/ditutup |
| 📊 | **Analytics** | Ringkasan, grafik rata-rata belajar 7 hari, dan tabel target/tugas yang belum selesai |
| 📁 | **Data & Laporan** | Ekspor ke CSV, simpan laporan TXT, dan buka file langsung di dalam aplikasi |
| 🔔 | **Suara & notifikasi** | Alarm saat timer selesai, suara klik, dan pop-up bergaya Studify |

## 🛠️ Teknologi

- **Python** + **Tkinter** untuk antarmuka
- **SQLite** untuk penyimpanan data lokal
- **Pillow** untuk gambar
- **pygame-ce** untuk audio

## 📦 Instalasi

1. Pasang [Python 3.10+](https://www.python.org/downloads/) (centang **Add Python to PATH**).
2. Unduh project ini:
   ```bash
   git clone https://github.com/USERNAME/Studify.git
   cd Studify
   ```
   > Ganti `USERNAME` dengan username GitHub kamu, atau pakai **Code → Download ZIP**.
3. Pasang library:
   ```bash
   python -m pip install -r requirements.txt
   ```
4. Jalankan:
   ```bash
   python studify.py
   ```
5. Buat akun lewat menu **Daftar**, lalu login.

## 🗂️ Struktur Project

```
Studify/
├── studify.py            # Kode utama aplikasi
├── requirements.txt      # Dependensi Python
├── README_PANDUAN.txt    # Panduan lengkap (Bahasa Indonesia)
└── assets/               # Logo, background, ikon, dan suara
```

## 💾 Lokasi Data

Database disimpan di luar folder project, di `%LOCALAPPDATA%\Studify\studify.db`,
sehingga akun dan jadwalmu tidak ikut ter-upload ke GitHub.

## 🧱 Membuat File EXE (opsional)

```bash
python -m pip install pyinstaller
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name Studify --icon "assets\studify.ico" ^
  --add-data "assets;assets" --collect-all pygame studify.py
```

Hasilnya ada di `dist\Studify.exe`. Perintah di atas untuk Command Prompt Windows.

## 📝 Catatan

- Pengingat jadwal hanya diperiksa saat aplikasi terbuka dan sudah login.
- Jika audio tidak dapat dimuat, aplikasi tetap berjalan dengan suara bawaan sistem.

---

<div align="center">

Dibuat dengan ☕ untuk membantu belajar lebih terarah.

</div>
