# Ujian Akhir Semester (UAS) — Sesi 2: Implementasi Edge AI Deteksi Wajah & Pencatatan Riwayat

**Waktu Pengerjaan:** 1 Hari (Perorangan)  
**Target Pengumpulan:** Link Repository GitHub + Laporan Teknis (PDF)

---

## 1. Latar Belakang & Tugas

Kamu diminta membangun sistem **Deteksi Wajah & Pencatatan Riwayat Pengunjung berbasis Edge AI** berstandar produksi yang bisa dipantau dari luar jaringan kampus tanpa VPN:

- **NVIDIA Jetson AGX Xavier (`aarch64`)** di laboratorium berperan sebagai **Edge AI Server** yang menjalankan model deteksi wajah (**OpenCV DNN / YuNet ONNX**) untuk menghitung jumlah wajah pada foto, sekaligus menyimpan riwayat deteksi (waktu, jumlah wajah, latensi `ms`, dan suhu SoC) ke database persisten.
- **Microsoft Azure VPS (`x86_64`)** berperan sebagai **Dashboard Web Publik** berprotokol **HTTPS** untuk mengunggah foto dan menampilkan tabel riwayat pengunjung dari Jetson melalui VPN privat, di mana fitur pengelolaan/penghapusan riwayat dikunci khusus untuk administrator.

Repository *starter* ini hanya berisi kode aplikasi mentah dan model AI-nya—tanpa `Dockerfile`, `docker-compose.yml`, konfigurasi Nginx, maupun `.env`. Baca dulu kode aplikasinya untuk mengetahui port, *endpoint*, dan variabel lingkungan yang dibutuhkan, lalu bangun seluruh infrastrukturnya dari nol.

### Struktur Folder Starter

```text
├── edge-ai/
│   ├── app.py
│   ├── face_detector.py
│   ├── requirements.txt
│   └── models/
│       ├── download_model.py
│       └── face_detection_yunet_2023mar.onnx
└── dashboard/
    ├── app.py
    ├── requirements.txt
    └── templates/
        ├── index.html
        └── admin.html
```

---

## 2. Target Infrastruktur yang Wajib Dicapai

1. **Inisialisasi Bersih Jetson dari Nol (Tanpa Flashing) & Manajemen Memori Cloud:**
   - Tanpa melakukan *flashing* ulang OS, akses unit Jetson secara *headless* melalui akun lab dasar, lalu lakukan **pembersihan awal (*clean-slate reset*)** dari sisa sesi sebelumnya: hentikan & hapus seluruh *container*/volume Docker lama, reset aturan UFW ke kondisi awal, dan pastikan VPN Tailscale sebelumnya sudah *logout*. Setelah bersih, buat akun pengguna baru **`uas-NIM`** (masukkan ke grup `sudo` dan `docker`), lalu kerjakan seluruh konfigurasi berikutnya menggunakan akun **`uas-NIM`** tersebut.
   - Pada VM Azure (1 GiB RAM), buat dan aktifkan **Linux Swap minimal 2 GB secara permanen** (`/etc/fstab`) agar tetap aktif setelah *reboot*.

2. **Keamanan Berlapis (*Zero-Trust*, HTTPS, & Proteksi Admin):**
   - Matikan login SSH memakai *password* serta matikan login `root` di kedua server (hanya autentikasi *SSH Key* yang boleh diterima; pada Jetson gunakan file konfigurasi *drop-in* seperti `/etc/ssh/sshd_config.d/99-uas.conf` agar mudah dipulihkan di akhir sesi).
   - Amankan domain publik Azure (`uas-nim.<region>.cloudapp.azure.com`) menggunakan **HTTPS (`443/tcp`)** dengan sertifikat SSL *self-signed*, serta arahkan seluruh akses `http://` (port `80`) secara otomatis (`301 Redirect`) ke `https://`.
   - *Firewall* di Azure (NSG & OS) hanya boleh membuka port SSH, HTTP, dan HTTPS.
   - *Firewall* di **Jetson** wajib menerapkan aturan ketat per-IP: trafik HTTP ke Jetson **hanya boleh diizinkan masuk dari alamat IP VPN milik VM Azure saja** (akses HTTP dari perangkat lain di VPN yang sama harus ditolak!). Port aplikasi *backend* di kedua server wajib tertutup rapat dari luar.
   - Kunci *endpoint* administrasi/reset riwayat (`/admin` atau `/api/logs/clear`) pada Nginx Azure menggunakan *HTTP Basic Auth* sementara halaman utama upload tetap terbuka untuk publik.

3. **Standar Produksi Container & Persistensi Database:**
   - Semua *container* dibangun dari satu repository GitHub hasil *fork* milikmu. Di dalam `Dockerfile`, aplikasi Python wajib dijalankan menggunakan *production server* dan berjalan sebagai **user non-root** di dalam *container*.
   - Pasang konfigurasi *healthcheck* pada *container*, pastikan database riwayat deteksi di Jetson tersimpan persisten di luar lapisan *container*, tambahkan *header* publik **`X-UAS-Student: Nama Lengkap - NIM`**, serta pastikan server sanggup menerima unggahan foto minimal **5 MB**.
   - Seluruh layanan wajib pulih otomatis saat proses dimatikan paksa maupun setelah perangkat di-*reboot*. File `.env`, file kredensial *Basic Auth*, sertifikat SSL, dan database lokal dilarang keras masuk ke GitHub.

4. **Penghematan Sumber Daya & Pemulihan Unit Lab di Akhir Sesi:**
   - Setelah seluruh pengujian dan pengambilan bukti selesai: hentikan VM Azure hingga berstatus *deallocated*; sedangkan pada Jetson, hentikan *container* Docker milikmu, hapus file *drop-in* *hardening* SSH (`/etc/ssh/sshd_config.d/99-uas.conf`) lalu *reload* layanan `ssh`, reset UFW agar akses SSH LAN akun lab dasar kembali terbuka untuk sesi berikutnya, serta *logout* VPN Tailscale.

---

## 3. Pengujian & Bukti yang Harus Disajikan di Laporan

Sajikan bukti (*screenshot* beserta analisis teknisnya) untuk seluruh skenario berikut:

1. **Setup Bersih Jetson (`uas-NIM`), Swap Cloud, & SSH Hardening:** Bukti pembersihan awal Jetson (Docker, UFW, dan Tailscale bersih) serta pembuatan/penggunaan akun `uas-NIM` (`id uas-NIM` & `whoami`), bukti Swap 2 GB aktif permanen di Azure (`free -h` & `/etc/fstab`), bukti *container* berjalan sebagai *user non-root*, serta bukti login SSH memakai *password* ditolak di kedua server.
2. **HTTPS Redirect, Deteksi Wajah (> 2 MB), & Proteksi Admin:** Bukti `http://` otomatis dialihkan ke `https://` beserta *header* `X-UAS-Student`, unggah minimal 3 foto (**salah satunya > 2 MB**) dari HP (kuota seluler, tanpa VPN) hingga tampil hasil deteksi wajah & tabel riwayat dari Jetson (`aarch64`, kernel `tegra`), serta buktikan *endpoint* admin menolak akses tanpa login (`401`) dan berhasil saat diberi kredensial (`200`).
3. **Uji Zero-Trust Firewall:** Buktikan akses HTTP ke IP VPN Jetson dari **Azure berhasil**, sedangkan akses HTTP langsung ke IP VPN Jetson dari **laptop kamu ditolak oleh *firewall* Jetson**, serta buktikan port *backend* tertutup di kedua server.
4. **Uji Persistensi Data (*Crash* & *Reboot*):** Catat daftar riwayat deteksi yang sudah masuk, matikan paksa proses aplikasi di Jetson lalu lanjutkan dengan *reboot* unit Jetson—buktikan *container* kembali `healthy` secara otomatis **dan seluruh riwayat deteksi sebelumnya tetap utuh**.
5. **Eksperimen Performa AI & Mode Daya:** Bandingkan waktu deteksi wajah (`ms`), jumlah *core* CPU aktif, suhu, dan daya Jetson pada mode daya bawaan vs mode performa penuh.
6. **Penutupan & Reset Lab:** Bukti Azure VM berstatus *deallocated*, serta pada Jetson bukti VPN sudah di-*logout* dan akses SSH dasar / UFW telah direset untuk sesi berikutnya.

---

## 4. Pertanyaan Analisis (Wajib Dijawab di Akhir Laporan)

1. Saat *container* dijalankan sebagai *user non-root* lalu kamu memetakan *bind mount / volume* dari direktori *host* untuk menyimpan file database, kendala `PermissionError` apa yang sering muncul dan bagaimana cara mengatasinya dengan benar tanpa mengembalikan *container* ke `root`?
2. Mengapa pembatasan aturan *firewall* di Jetson agar hanya menerima trafik dari IP VPN Azure saja jauh lebih aman dibandingkan sekadar mengandalkan jaringan Tailscale dengan aturan `ufw allow 80/tcp` biasa?
3. Apa fungsi Linux Swap pada VM Cloud berkapasitas RAM kecil (1 GiB), dan apa risiko performanya jika aplikasi terlalu sering memakai Swap (*thrashing*)?

---

## 5. Bobot Penilaian & Pengumpulan

- **Hardening Infrastruktur (Setup Bersih `uas-NIM`, Swap, Non-Root Docker, SSH, HTTPS Redirect, Zero-Trust Firewall):** 35%
- **Integrasi Edge AI Deteksi Wajah ↔ Dashboard Azure (Upload > 2 MB & Proteksi Basic Auth):** 30%
- **Uji Ketahanan (*Crash*, *Reboot*, Persistensi Database, Healthcheck) & Eksperimen Mode Daya:** 20%
- **Kedalaman Analisis Laporan, Jawaban 3 Pertanyaan, & Penutupan Wajib (*Deallocate* & *Logout*):** 15%

Kumpulkan laporan dalam format **PDF** (cantumkan link repo GitHub di halaman awal) ke Google Drive menggunakan akun students UNNES pada folder **`UAS_Sesi2_NIM_Nama Lengkap`** maksimal **1 hari** setelah sesi dimulai.
