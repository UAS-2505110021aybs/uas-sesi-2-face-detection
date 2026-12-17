# Ujian Akhir Semester (UAS) — Sesi 2: High-Availability Edge AI Face Detection Cluster & Secure Cloud Gateway

**Waktu Pengerjaan:** 1 Hari (Kelompok 2–3 Orang)  
**Target Pengumpulan:** Link Repository GitHub Organization Kelompok + Laporan Teknis Kelompok (PDF)

---

## 1. Latar Belakang & Tugas

Kelompokmu (2–3 mahasiswa) diminta membangun sistem **Deteksi Wajah & Pencatatan Riwayat Pengunjung berbasis Edge AI dengan ketersediaan tinggi (*High-Availability Hybrid Cloud–Edge*)** berstandar produksi yang bisa diakses dari luar jaringan kampus tanpa VPN, tahan terhadap kegagalan salah satu *worker*, serta terlindungi dari spam maupun akses admin ilegal:

- **NVIDIA Jetson AGX Xavier (`aarch64`)** di laboratorium berperan sebagai **Multi-Replica Edge AI Cluster** yang menjalankan minimal **2 *container worker* deteksi wajah (`edge-ai-1` & `edge-ai-2`, OpenCV DNN / YuNet ONNX)** di belakang **Nginx Load Balancer internal** di Jetson, serta berbagi satu database **SQLite (mode WAL)** persisten untuk mencatat waktu, jumlah wajah, latensi `ms`, suhu SoC, dan *worker* penangan.
- **Microsoft Azure VPS (`x86_64`)** berperan sebagai **Dashboard Web Publik & Security Gateway** berprotokol **HTTPS** yang menerapkan pembatasan laju permintaan (*rate limiting*), menyisipkan token otorisasi internal ke Jetson via VPN privat, mengunci pengelolaan/reset & ekspor riwayat admin dengan autentikasi web, serta menampilkan hasil deteksi dan distribusi beban *worker*.

Repository *starter* ini hanya berisi kode aplikasi mentah dan model AI-nya—tanpa `Dockerfile`, `docker-compose.yml`, konfigurasi Nginx, maupun `.env`. Baca dulu kode aplikasinya untuk mengetahui port, *endpoint*, serta variabel lingkungan yang dibutuhkan (termasuk pengenal *worker*), lalu bangun seluruh infrastrukturnya dari nol secara kolaboratif.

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

1. **Kolaborasi GitHub Organization, Multi-User Jetson dari Nol (Tanpa Flashing), & Manajemen Memori Cloud:**
   - Buatlah satu **GitHub Organization** untuk kelompokmu lalu *fork* repository *starter* ini ke dalam Organization tersebut. Setiap anggota kelompok (2–3 orang) **wajib berkontribusi aktif** menggunakan branch terpisah masing-masing dan menggabungkannya via **Pull Request (PR)** ke branch `main` (pengumpulan dengan *commit* hanya dari 1 akun tidak diterima).
   - Tanpa melakukan *flashing* ulang OS, akses unit Jetson secara *headless* melalui akun lab dasar, lalu lakukan **pembersihan awal (*clean-slate reset*)** dari sisa sesi sebelumnya: hentikan & hapus seluruh *container*/volume Docker lama, reset aturan UFW ke kondisi awal, dan pastikan VPN Tailscale sebelumnya sudah *logout*. Setelah bersih, buat akun Linux tersendiri untuk **setiap anggota kelompok (`uas-NIM1`, `uas-NIM2`, dst.)** dan masukkan seluruhnya ke grup `sudo` serta `docker`, lalu pasang *SSH public key* masing-masing anggota dari laptop masing-masing.
   - Pada VM Azure (1 GiB RAM), buat dan aktifkan **Linux Swap minimal 2 GB secara permanen** (`/etc/fstab`) agar tetap aktif setelah *reboot*.

2. **Keamanan Berlapis (*Zero-Trust*, HTTPS, Rate Limit, Basic Auth, & Token Internal):**
   - Matikan login SSH memakai *password* serta matikan login `root` di kedua server (hanya autentikasi *SSH Key* yang boleh diterima; pada Jetson gunakan file konfigurasi *drop-in* seperti `/etc/ssh/sshd_config.d/99-uas.conf` agar mudah dipulihkan di akhir sesi).
   - Amankan domain publik Azure (`uas-kelompok.<region>.cloudapp.azure.com`) menggunakan **HTTPS (`443/tcp`)** dengan sertifikat SSL *self-signed*, serta arahkan seluruh akses `http://` (port `80`) secara otomatis (`301 Redirect`) ke `https://`.
   - *Firewall* di Azure (NSG & OS) hanya boleh membuka port SSH, HTTP, dan HTTPS.
   - *Firewall* di **Jetson** wajib menerapkan aturan ketat per-IP: trafik HTTP ke Nginx Load Balancer di Jetson **hanya boleh diizinkan masuk dari alamat IP VPN milik VM Azure saja** (akses HTTP langsung ke Jetson dari laptop anggota kelompok di VPN yang sama harus ditolak!). Seluruh port aplikasi *backend* di kedua server wajib tertutup rapat dari host/publik.
   - Konfigurasikan Nginx di Azure agar:
     - Menyisipkan *secret header* internal (`X-Edge-Token`) yang cocok dengan nilai `.env` di seluruh *worker* Jetson sehingga *request* tanpa token ditolak.
     - Menerapkan **Rate Limiting** (maksimal 2 permintaan/detik per IP, kelebihan wajib ditolak dengan status **`429`**).
     - Mengunci halaman **`/admin`** beserta *endpoint* **`/api/logs/clear`** dan **`/api/logs/export`** menggunakan **HTTP Basic Auth**, sementara halaman utama `/` dan unggahan `/api/detect-faces` tetap terbuka untuk publik.

3. **High-Availability Multi-Replica Container, Load Balancing, & Shared SQLite Database:**
   - Semua *container* dibangun dari repository GitHub Organization milik kelompok. Di dalam `Dockerfile`, aplikasi Python wajib dijalankan menggunakan *production server* (bukan *development server* bawaan) dan berjalan sebagai **user non-root** di dalam *container*.
   - Pada Jetson, jalankan minimal **2 *replica container* `edge-ai` (`edge-ai-1` & `edge-ai-2`)** di belakang Nginx Load Balancer internal pada jaringan Docker privat yang sama. Kedua *replica* wajib memetakan **satu *shared persistent volume*** yang sama sehingga database SQLite tersimpan di luar *container* dan mampu menangani penulisan konkuren dari kedua *worker*.
   - Pasang konfigurasi *healthcheck* pada seluruh *container*, tambahkan *header* respons publik **`X-UAS-Group: Kelompok X - NIM1, NIM2, NIM3`**, pastikan server sanggup menerima unggahan foto minimal **5 MB**, dan atur agar seluruh layanan pulih otomatis saat *crash* maupun setelah perangkat di-*reboot*. File `.env`, file kredensial *Basic Auth*, sertifikat SSL, dan database lokal dilarang keras masuk ke GitHub.

4. **Penghematan Sumber Daya & Pemulihan Unit Lab di Akhir Sesi:**
   - Setelah seluruh pengujian dan pengambilan bukti selesai: hentikan VM Azure hingga berstatus *deallocated*; sedangkan pada Jetson, hentikan seluruh *container* Docker milikmu, hapus file *drop-in* *hardening* SSH (`/etc/ssh/sshd_config.d/99-uas.conf`) lalu *reload* layanan `ssh`, reset UFW agar akses SSH LAN akun lab dasar kembali terbuka untuk sesi berikutnya, serta *logout* VPN Tailscale.

---

## 3. Pengujian & Bukti yang Harus Disajikan di Laporan

Sajikan bukti (*screenshot* beserta analisis teknisnya) untuk seluruh skenario berikut:

1. **Kolaborasi GitHub PR, Multi-User Jetson (`uas-NIM`), Swap Cloud, & SSH Hardening:** Bukti riwayat Pull Request ter-merge dari seluruh anggota di GitHub Organization, bukti pembersihan awal Jetson (Docker, UFW, dan Tailscale bersih) serta login SSH masing-masing akun anggota (`uas-NIM1`, `uas-NIM2`, dst.), bukti Swap 2 GB aktif permanen di Azure (`free -h` & `/etc/fstab`), bukti seluruh *container* berjalan sebagai *user non-root*, serta bukti login SSH memakai *password* ditolak di kedua server.
2. **HTTPS Redirect, Multi-Worker Load Balancing, & Deteksi Wajah Publik (> 2 MB):** Bukti `http://` otomatis dialihkan ke `https://` beserta *header* `X-UAS-Group`, lalu unggah minimal 3 foto secara bergantian (**salah satunya > 2 MB**) dari HP anggota (kuota seluler, tanpa VPN) hingga tampil hasil deteksi wajah & tabel riwayat dari Jetson (`aarch64`, kernel `tegra`) **dan terbukti beban terbagi ke `edge-ai-1` maupun `edge-ai-2`**.
3. **Uji Keamanan Berlapis (Zero-Trust Firewall, Token, Rate Limit `429`, & Basic Auth `401`→`200`):**
   - Buktikan akses HTTP ke IP VPN Jetson dari **Azure berhasil (`200 OK`)**, sedangkan akses HTTP langsung ke IP VPN Jetson dari **laptop anggota ditolak *firewall* Jetson**, akses tanpa `X-Edge-Token` ditolak (`401`), serta port *backend* tertutup di kedua server.
   - Kirim 15 permintaan cepat beruntun ke `https://uas-kelompok...` dan buktikan kelebihan permintaan ditolak dengan **`429`**.
   - Buktikan `/admin`, `/api/logs/clear`, dan `/api/logs/export` menolak akses tanpa login (`401`) dan berhasil saat diberi kredensial *Basic Auth* (`200`).
4. **Uji High-Availability (*Zero-Downtime Worker Kill*) & *Full Reboot* Persistensi Database:**
   - Catat daftar riwayat yang sudah masuk, lalu matikan paksa (`docker kill`) `edge-ai-1` sembari anggota lain mengunggah foto—buktikan sistem **tetap merespons `200 OK` (*zero-downtime*)** melalui `edge-ai-2` dan `edge-ai-1` pulih otomatis menjadi `healthy`.
   - Lanjutkan dengan *reboot* unit Jetson secara penuh—buktikan seluruh *stack* kembali `healthy` secara otomatis **dan seluruh riwayat deteksi wajah pada database SQLite bersama tetap utuh**.
5. **Benchmark Beban Konkuren & Eksperimen Mode Daya:** Lakukan unggahan foto wajah secara bersamaan dari anggota kelompok, lalu bandingkan waktu deteksi (`ms`), jumlah *core* CPU aktif, suhu, dan daya Jetson (`sudo tegrastats`) pada mode daya bawaan vs mode performa penuh (`MAXN`).
6. **Penutupan & Reset Lab:** Bukti Azure VM berstatus *deallocated*, serta pada Jetson bukti VPN sudah di-*logout* dan akses SSH dasar / UFW telah direset untuk sesi berikutnya.

---

## 4. Pertanyaan Analisis (Wajib Dijawab di Akhir Laporan)

1. Saat **dua *container worker non-root* (`edge-ai-1` & `edge-ai-2`)** memetakan *shared bind mount / volume* yang sama untuk menulis ke satu database SQLite, kendala `PermissionError` dan kesalahan *concurrency* (`database is locked`) apa yang dapat muncul, serta mengapa mode **SQLite WAL (*Write-Ahead Logging*)** bersama pengaturan hak akses direktori/file mampu mengatasinya tanpa mengembalikan *container* ke `root`?
2. Mengapa pembatasan aturan *firewall* di Jetson agar hanya menerima trafik dari IP VPN Azure saja, dipadukan dengan `X-Edge-Token`, *Rate Limiting* (`429`), dan *HTTP Basic Auth* (`401`), jauh lebih aman dibandingkan sekadar mengandalkan jaringan Tailscale dengan `ufw allow 80/tcp` biasa?
3. Apa fungsi Linux Swap pada VM Cloud berkapasitas RAM kecil (1 GiB), dan apa risiko performanya jika aplikasi atau *gateway* terlalu sering memakai Swap (*thrashing*)?
4. Berdasarkan angka latensi (`ms`), suhu SoC, dan konsumsi daya dari eksperimen beban konkuren kelompokmu, mode daya mana yang paling ideal untuk operasional kamera pengawas wajah 24 jam nonstop? Jelaskan alasannya.

---

## 5. Bobot Penilaian & Pengumpulan

- **Kolaborasi GitHub Organization (PR Tiap Anggota) & Hardening Infrastruktur (Multi-User `uas-NIM`, Swap, Non-Root Docker, SSH, HTTPS Redirect, Zero-Trust Firewall):** 30%
- **Integrasi Cluster Edge AI Multi-Replica (`edge-ai-1` & `edge-ai-2`) ↔ Gateway Azure (Upload > 2 MB, `X-Edge-Token`, Rate Limit `429`, Basic Auth `/admin`):** 35%
- **Uji High-Availability (*Zero-Downtime Worker Crash*), *Reboot* Persistensi Database, & Benchmark Konkuren Mode Daya:** 20%
- **Kedalaman Analisis Laporan Kelompok (Tabel Pembagian Tugas), Jawaban 4 Pertanyaan, & Penutupan Wajib (*Deallocate* & *Reset Lab*):** 15%

Kumpulkan laporan kelompok dalam format **PDF** (cantumkan link repo GitHub Organization serta tabel pembagian tugas & kontribusi PR tiap anggota di halaman awal) ke Google Drive menggunakan akun students UNNES pada folder **`UAS_Sesi2_KelompokX_NIMKetua_NamaKetua`** maksimal **1 hari** setelah sesi dimulai.
