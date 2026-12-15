STUDIFY — PANDUAN UNTUK MENJALANKAN 

Studify adalah aplikasi desktop (Windows) untuk merencanakan jadwal belajar,
tugas, dan timer fokus. Dibuat dengan Python (Tkinter + SQLite).

ISI FOLDER
- studify.py              Kode utama aplikasi
- requirements.txt        Daftar library tambahan
- assets/background.webp  Latar belakang
- assets/logo.webp        Logo
- assets/studify.ico      Ikon jendela
- assets/click.wav        Suara saat tombol diklik
- assets/notification.mp3 Suara notifikasi pengingat
- assets/alarm.wav        Suara saat timer selesai


A. PERSIAPAN
1. Pasang Python 3.10 atau lebih baru (64-bit) dari python.org.
   Centang "Add Python to PATH" saat instalasi.
2. Unduh project ini (GitHub: Code > Download ZIP, atau git clone),
   lalu ekstrak.
3. Buka Command Prompt di folder Studify:
   buka folder di File Explorer, klik address bar, ketik cmd, tekan Enter.
4. Cek Python:
   python --version
      atau
   py --version


B. MENJALANKAN APLIKASI
1. Pasang library:
   python -m pip install -r requirements.txt
               atau
   py -m pip install -r requirements.txt

2. Jalankan:
   python studify.py
      atau
   py studify.py

3. Buat akun lewat menu Daftar, lalu login.
4. Data akun dan jadwal tersimpan lokal di:
   %LOCALAPPDATA%\Studify\studify.db
   (di luar folder project, jadi tidak ikut ter-upload ke GitHub)


C. FITUR APLIKASI
1. Jendela
   - Aplikasi terbuka dalam keadaan layar penuh (maximize).
   - Tetap bisa di-minimize dan diubah ukurannya.
   - Saat ada notifikasi (timer selesai, pengingat jadwal), ukuran jendela
     tidak berubah.
2. Navigasi
   - Menu di bilah bawah: Dashboard, Kalender, Timer, Analytics,
     Data & Laporan, nama pengguna, dan tombol Keluar akun.
3. Kalender
   - Klik tanggal untuk melihat kegiatan, lalu tambah jadwal belajar
     atau tugas.
   - Daftar kegiatan di panel kanan bisa di-scroll (mouse atau scrollbar).
4. Timer
   - Pomodoro: 25 menit fokus dan 5 menit istirahat otomatis hingga 4 sesi.
   - Fleksibel: isi durasi (1-600 menit), tekan "Terapkan durasi", lalu
     tekan Mulai. Setelah selesai, timer kembali ke 00:00.
   - Timer berjalan di latar belakang; menu lain tetap bisa dibuka.
   - Di menu selain Timer, muncul pop-up timer kecil di kanan bawah
     (Jeda/Lanjut, Buka Timer). Pop-up bisa digeser, tombol X
     menyembunyikannya sementara.
   - Jika jendela utama di-minimize atau ditutup (X) saat timer berjalan,
     timer tetap berjalan di jendela pop-up terpisah
     (Jeda/Lanjut, Buka Studify, Keluar).
   - Saat timer selesai, alarm berbunyi, jendela utama tampil kembali,
     dan muncul notifikasi tanpa mengunci aplikasi.
5. Analytics
   - Kartu ringkasan, grafik rata-rata belajar 7 hari terakhir, serta tabel
     target belajar dan tugas yang belum selesai.
   - Baris berstatus "Terlewat" ditandai merah.
6. Data & Laporan
   - Ekspor jadwal dan tugas ke CSV, simpan laporan belajar ke TXT.
   - Buka file CSV/TXT di dalam aplikasi.
7. Notifikasi
   - Semua pop-up memakai gaya dan logo Studify.


D. CATATAN
- Pengingat jadwal hanya diperiksa saat aplikasi terbuka dan pengguna
  sudah login.
- Jika audio tidak dapat dimuat, aplikasi tetap berjalan dan memakai
  suara bawaan sistem.


E. (OPSIONAL) MEMBUAT FILE EXE
Tidak wajib. Aplikasi sudah bisa dipakai lewat "python studify.py".
Jika ingin membuat Studify.exe, jalankan di folder Studify:

   python -m pip install pyinstaller
   python -m PyInstaller --noconfirm --clean --onefile --windowed ^
     --name Studify --icon "assets\studify.ico" ^
     --add-data "assets;assets" --collect-all pygame studify.py

      atau 
   py -m pip install pyinstaller
   py -m PyInstaller --noconfirm --clean --onefile --windowed ^
     --name Studify --icon "assets\studify.ico" ^
     --add-data "assets;assets" --collect-all pygame studify.py

Hasilnya ada di dist\Studify.exe. Jangan upload folder dist/build ke
repo; bagikan EXE lewat fitur Releases di GitHub.
