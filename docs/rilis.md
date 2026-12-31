# Dari perubahan lokal sampai layanan berjalan

Ini rancangan integrasi. Pemilik sistem perlu menghubungkan pipeline ke repositori, lingkungan, identitas dan alat observasi yang dipakai organisasi. Paket ini mengirim PR dan menggabungkannya hanya ketika Anda menekan tombolnya. Ia tidak membuat workflow, memberi hak akses, memicu deployment, atau memberi persetujuan resmi.

## Yang sudah ada dan yang perlu dihubungkan

Sampai merge, alurnya ditegakkan Board: pemeriksaan, PR, CI pada commit yang sama, lalu G3. Setelah merge, `rollout` dan `operate` berupa daftar periksa: tim menyiapkan langkah di `launch.md`, Anda atau pipeline yang menjalankannya, lalu hasilnya dicatat di `rollout.md` dan `outcome.md`. Untuk menghubungkannya, tentukan:

1. Tempat layanan berjalan, dan siapa yang boleh merilis ke sana.
2. Pipeline yang membangun artefak dari branch utama setelah merge.
3. Cara kembali ke versi sebelumnya, dan kapan terakhir dilatih.
4. Tempat melihat SLO, galat dan biaya, serta siapa yang menerima alarmnya.

## Tahap

| Tahap | Pemilik eksekusi | Syarat keluar | Jika gagal |
|---|---|---|---|
| Perubahan | Engineer | Diff terbatas, tes terkait dan rencana pembatalan | Perbaiki di branch kartu yang sama |
| Integrasi | CI dan pemeriksa independen | Tes, pemeriksaan akses, evaluasi model jika perlu, review pada commit yang tepat | Hentikan sebelum promosi |
| Build | CI tepercaya | Satu artefak berversi dan digest tercatat | Jangan gunakan build dari terminal agen |
| Staging | Pipeline | Artefak yang sama lulus smoke test, kompatibilitas, migrasi dan latihan pemulihan | Tahan, simpan bukti |
| Produksi | Pipeline terproteksi | Pemilik berwenang meloloskan revisi, lingkungan dan digest yang sama sesuai kebijakan | Tunggu keputusan di sistem rilis |
| Canary | SRE dan pengendali rollout | Sampel dan durasi cukup, bandingkan kontrol, alarm serta batas produk terpenuhi | Jeda atau alihkan trafik kembali |
| Setelah rilis | Pemilik layanan dan Product Analyst | Versi aktif terverifikasi, SLO sehat, hasil pengguna diamati | Mitigasi, investigasi dan tindak lanjut |

## Contoh kebijakan percobaan

Untuk fitur pencarian, uji internal bisa mendahului canary 5%, 25%, lalu 100%. Tetapkan volume, durasi, segmen, dan batas awal sebelum melihat hasil. Contoh simulasi untuk setiap tahap terbatas adalah minimal 15 menit DAN 1.000 permintaan per kelompok. Hitung p95 dari distribusi latensi tiap kelompok, bukan rata-rata persentil. Jika sampel atau telemetri kurang, tahan promosi. Jika p95 kandidat melebihi 2 detik atau laju kesalahan memburuk lebih dari 0,5 poin persentase dibanding kontrol pada jendela penilaian, kembalikan trafik dan investigasi. Insiden akses data perlu ditangani segera tanpa menunggu volume minimum. Semua angka harus dikalibrasi terhadap trafik serta SLO layanan. Hit@5 dari korpus berlabel tidak otomatis tersedia untuk trafik produksi.

Pisahkan perubahan skema yang sulit dibalik. Pertahankan kompatibilitas versi lama, uji pemulihan data dan tunda penghapusan kolom. Mengembalikan versi aplikasi saja mungkin tidak memulihkan data. Setelah 100%, pantau SLO dan waktu pengguna menyelesaikan tugas. Simpan keputusan, waktu, revisi, pemilik, metrik dan tautan run. Jika gagal, tinjau kronologi tanpa menyalahkan individu dan beri setiap tindak lanjut pemilik serta tenggat.

## Supaya satu percakapan tetap cukup

Lead dapat membaca status pipeline dan merangkum satu permintaan keputusan, misalnya “Rilis kandidat A ke kelompok internal atau batalkan?” Bila sistem resmi mewajibkan identitas manusia, sediakan tautan langsung ke halaman persetujuan. Respons chat tidak menggantikan verifikasi identitas. Untuk layanan yang sudah punya kebijakan promosi otomatis, biarkan pipeline menerapkannya. Gunakan akun terpisah, hak minimum, kredensial berumur pendek dan pemisahan lingkungan. Lindungi konfigurasi pipeline dari perubahan sepihak pembuat kode.

## Rujukan teknis

- [SpaceX, Starship Flight 10](https://www.spacex.com/launches/starship-flight-10) mengilustrasikan uji terarah untuk memperoleh data. Adaptasi di sini berupa eksperimen dalam sandbox.
- [Google SRE, Canarying Releases](https://sre.google/workbook/canarying-releases/) menjelaskan perbandingan kandidat dengan kontrol.
- [GitHub Actions, Deployment environments](https://docs.github.com/en/actions/concepts/workflows-and-actions/deployment-environments) memberi contoh kontrol sebelum job berjalan. Ketersediaan aturan bergantung paket dan visibilitas repo.
