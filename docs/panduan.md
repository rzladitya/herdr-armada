# Panduan Armada 3.3

**Tim agent di Herdr, dipimpin Atlas. Windows · Herdr App 0.1.21 · plugin mission 3.5.0**

Armada adalah nama baru Herdr Mission Control v2. Data, kartu dan profilnya sama. Nama teknis seperti `mission:lead`, `MISSION_*`, `docs/mission` dan `~/.herdr-mission` sengaja tidak berubah supaya sesi dan riwayat lama tetap terbaca.

Satu layar untuk satu tim: Projects dan sesi di kiri, terminal di tengah, Explorer dan Git Changes di kanan, lalu Activity, Mission Map, Logs dan Kanban Board di bawah.

## Mulai bekerja

1. Daftar proyek kosong sampai Anda mengisinya. Tekan **Add project** atau **+** di samping PROJECTS dan pilih root proyek lokal. Jika folder itu sudah punya space di Herdr, space tersebut dipakai lagi beserta terminal, sesi dan riwayatnya.
2. Tekan **New session** di bawah proyek, beri nama, lalu **Buka Atlas**. Claude Code terbuka di tab baru dengan nama itu. Launcher tidak memasang plugin secara global.
3. Tulis tujuan di terminal Atlas. Spesialis yang dipanggil muncul di bawah sesinya pada sidebar, di Activity, dan di Mission Map.
4. Klik proyek untuk pindah workspace; tab terakhirnya tetap terpilih. Klik **Atlas · Orchestrator** untuk kembali ke terminalnya. Klik spesialis untuk melihat detailnya. Agent yang mempunyai terminal sendiri langsung membuka terminal itu.

Dari terminal, ketik **`atlas`** di folder proyek atau subfolder mana pun di dalamnya. Atlas terbuka di tab yang sama untuk proyek itu. `claude` tetap membuka Claude Code biasa: tanpa tim, penjaga dan Board. Bila itu terjadi di sebuah proyek, header terminal menampilkan **Claude biasa, bukan Atlas** dengan tombol **Buka Atlas**.

Explorer menandai perubahan seperti VS Code: **M** diubah, **U** baru dan belum dilacak Git, **A** baru dan sudah di-stage, **!** konflik. Folder yang berisi perubahan mendapat titik, dan berkas yang diabaikan Git berwarna abu-abu. Berkas yang dihapus ada di panel Changes.

Klik sebuah berkas untuk melihat isinya di bawah Explorer. Dari sana, **Split** membukanya di kanan terminal untuk dibaca atau disunting sambil bekerja, dan **Edit ↗** (**Buka ↗** untuk Markdown) membukanya di tab sendiri. Di samping terminal cukup satu berkas: berkas berikutnya menggantikannya, kecuali masih ada suntingan yang belum disimpan. Tutup dengan **×** di header berkas. Bila ada suntingan yang belum disimpan, tekan dua kali. **×** di header terminal yang sedang menjalankan program, termasuk Atlas, bertanya dulu. Pintasan Herdr Ctrl+Shift+X menutup panel yang bergaris oranye tanpa bertanya, termasuk terminal Atlas.

### Membaca Markdown

Berkas `.md` langsung tampil rapi untuk dibaca, baik dari Explorer, di samping terminal, maupun dari Inbox. Tombolnya ada di bawah dokumen:

- **Edit** menampilkan teks aslinya untuk disunting, dan **Baca** kembali ke tampilan rapi. Suntingan yang belum disimpan ikut terlihat saat membaca.
- **Daftar isi** menampilkan semua judul. Klik satu judul untuk melompat ke sana. Di panel yang sempit, daftar ini menggantikan halaman sampai Anda memilih.
- **Cari**, atau Ctrl+F, mencari kata, juga di dalam tabel dan kode. Enter maju ke hasil berikutnya, Esc menutup.
- **Salin** di pojok kode menyalin isinya. Warna dan tombol ini ada pada 100 kode pertama dalam satu dokumen.

Tautan ke berkas lain di proyek terbuka di tab baru, langsung di bagian yang dituju. Alamat web terbuka di browser. Tautan ke luar folder proyek dan jenis tautan lain tidak dibuka.

Bila agent menulis ulang dokumen yang sedang terbuka, isinya berubah sendiri dalam beberapa detik. Suntingan Anda yang belum disimpan tidak pernah ditimpa; editor memberi tahu bahwa berkasnya juga berubah di disk.

Gambar hanya tampil sebagai nama berkasnya, dan diagram Mermaid tampil sebagai kode.

## Agent Manager

Tombol **Agent Manager** membuka 28 profil: satu orchestrator dan 27 spesialis. Setiap profil berisi nama, role, agent code, model, batas giliran, delegasi, system prompt, tools, dan berkas yang boleh diubah. Daftarnya dikelompokkan menurut fase kerja.

- **Berkas yang boleh diubah** berisi dua pilihan. *Berkas proyek* untuk peran yang menulis kode atau dokumentasi. *Hanya docs/mission* untuk peran yang merencanakan atau memeriksa. Pilihan ini ditegakkan sebelum tool dijalankan.

- **Simpan** membuat versi baru setelah validasi lulus. Sesi berikutnya memakainya; sesi yang sedang berjalan tetap memakai versi ketika ia dimulai. Status bar menampilkan keduanya, misalnya `G3 · P1` untuk versi global 3 dan versi proyek 1.
- **Scope** menentukan lapisan. Global berlaku di semua proyek. Memilih nama proyek membuat override untuk proyek itu saja.
- Suntingan yang belum disimpan menjadi **draft lokal** dan tetap ada setelah tab ditutup. Draft tidak pernah masuk ke sesi.
- **Reset** membuang draft lalu melepas perubahan pada scope itu. Agent buatan sendiri kembali ke versi tersimpannya.
- **Delete** ditolak selama profil lain masih merujuknya. **Riwayat** memulihkan versi mana pun, termasuk profil yang dihapus.
- Jika profil sudah berubah sejak dibuka, penyimpanan ditolak dan draft dipertahankan.
- Orchestrator bisa diganti nama, tetapi ID `mission:lead` tetap, dan ia tidak dapat dinonaktifkan atau dihapus.
- `{{nama}}` dalam prompt diisi nama orchestrator, `{{katalog}}` diisi daftar spesialis aktif, dan `{{standar}}` diisi aturan akses serta standar kerja tim yang sesuai dengan tools peran itu. Semuanya diisi ketika sesi dimulai. Isi standarnya ada di folder `standards`.

Batas delegasi adalah dua lapis dan tiga spesialis bersamaan, diterapkan lewat variabel Claude Code pada launcher. Daftar **Boleh memanggil** ditegakkan oleh penjaga di bawah. Batas tools dan giliran ditegakkan oleh Claude Code.

## Agent code dan model

Setiap role mempunyai **Agent code** (CLI yang menjalankannya) dan **Model**. Bawaannya Claude Code dengan pembagian ini, yang juga terlihat di sidebar Agent Manager:

| Model | Role |
|---|---|
| Fable | Solution Architect, R&D Lead |
| Opus | Atlas, Software Architect, Privacy, Database, Security |
| Sonnet | 21 role lainnya |

Pembagian itu adalah default paket, jadi **Reset** mengembalikan role ke sana. Mengubahnya di Agent Manager membuat versi baru seperti perubahan lain. *Inherit* berarti ikut model sesi Claude Anda.

| Agent code | Daftar model | Yang membatasi |
|---|---|---|
| Claude Code | Inherit, Fable, Opus, Sonnet, Haiku, atau ID lengkap `claude-…` | Penjaga Mission |
| Codex | Dibaca dari Codex di komputer Anda | Penjaga Mission dan sandbox Codex |
| OpenCode | Dibaca dari OpenCode di komputer Anda, ditulis `penyedia/model` | Penjaga Mission |

Daftar model dibaca ulang paling sering sekali sehari ketika Anda memilih agent code itu. **Ketik ID model…** menerima nama yang belum ada di daftar. Form memberi tanda bila nama itu tidak dikenal CLI-nya, karena nama yang salah baru gagal ketika role dipanggil. Login memakai akun yang sudah Anda pasang di CLI masing-masing.

Cara kerjanya: sesi dan Atlas selalu berjalan di Claude Code. Role yang memakai Codex atau OpenCode diwakili kurir kecil (Haiku) yang hanya boleh menyerahkan satu tiket. Claude Code meminta izin Anda untuk perintah itu sesuai mode izinnya, lalu CLI lain mengerjakan mandat yang utuh dan jawabannya kembali ke Atlas. Tindakannya tampil di Activity seperti role lain, dan Detail agent menyebut agent code-nya.

- **Isi proyek yang dibaca role itu dikirim ke penyedia model CLI tersebut.** Pilih hanya untuk proyek yang boleh dikirim ke sana.
- Role yang memanggil agent lain (Atlas, Solution Architect, R&D Lead) tetap di Claude Code.
- Berkas `.env`, kunci dan folder kredensial ditolak dibaca lewat tool dan perintah yang menyebut namanya. Skrip proyek yang membacanya sendiri tidak terdeteksi.
- Server MCP, plugin dan izin milik CLI Anda tidak dibawa ke role. Penyedia model OpenCode dibawa.
- Codex: tool web tidak tersedia. Role *Hanya docs/mission* tidak bisa menulis di luar folder itu dan folder temp, walau lewat skrip. Akses jaringan dihalangi untuk alat umum (curl, git, npm, pip), tetapi tidak sepenuhnya bila sandbox Windows Codex dalam mode `unelevated`. Batas giliran tidak berlaku.
- OpenCode tidak mempunyai sandbox; batasnya sama dengan role di Claude Code.
- Setiap tugas dibatasi 30 menit. Menghentikan perintahnya di Claude Code juga menghentikan CLI lain.

## Fase, gerbang dan dokumen

Atlas menetapkan ukuran setiap tugas. Ukuran menentukan jalannya:

| Ukuran | Untuk | Fase | Keputusan Anda |
|---|---|---|---|
| S | Bug kecil, teks, gaya | build, verify | Melihat hasil akhir |
| M | Fitur dalam satu layanan | discovery, design, build, verify, readiness, rollout, operate | G2, G3 |
| L | Lintas layanan, login, data pribadi, pembayaran, migrasi | sama seperti M | G1, G2, G3 |

G1 menanyakan apakah idenya layak dibangun, G2 apakah desainnya disetujui, dan G3 apakah boleh dirilis. Kartu menampilkan fase dan ukurannya, misalnya `Verify · M`. Klik kartu untuk melihat jalur fasenya, dokumen yang bisa dibuka, dan apa yang masih kurang.

Dokumen setiap tugas ada di `docs/mission/<ID>/` dalam proyek dan ikut di-commit bersama kartunya: `prd.md`, `design.md`, `test-plan.md`, `threat-model.md` (L), `review.md`, `verification.md`, `security-review.md` (L), `launch.md`, `rollout.md` dan `outcome.md`. Anda boleh menyuntingnya. `changes.patch` dan `proposal.json` diabaikan Git.

Board menolak pindah fase atau selesai bila:
- dokumen fase itu belum terisi, atau putusan pemeriksanya BLOKIR;
- gerbangnya belum Anda setujui, atau dokumennya berubah setelah Anda setujui;
- kode berubah setelah diperiksa. Pemeriksaan terikat pada isi kode saat diff diambil, bukan pada nama commit.

**Lama pemeriksaan.** Quality, Security, Performance dan Evaluation membatasi pengukuran, simulasi dan uji beban sampai 5 menit per tugas, mulai dari sampel kecil. Tes proyek, build dan pemeriksaan wajib tidak dibatasi. Angka performa dari sampel kecil lebih kasar; bila Anda butuh yang teliti, minta Atlas menyebut batas yang lebih panjang atau memanggil Performance Engineer. Setelah perbaikan, semua tes otomatis dijalankan lagi, sedangkan pemeriksaan manual cukup pada temuan lama dan bagian yang berubah. Ini aturan di prompt, bukan batas yang ditegakkan penjaga.

Board memeriksa bahwa bukti ada dan cocok dengan kodenya. Ia tidak menilai apakah isinya benar. Di proyek tanpa Git, pengikatan ke kode tidak tersedia.

Anda tetap bisa menutup kartu kapan pun lewat tombol **Tutup tugas**; Board mencatatnya sebagai keputusan Anda. Bila fasenya belum tuntas, tombol itu meminta ditekan dua kali. Kartu yang Anda tutup bisa dibuka lewat **Buka lagi**: ia kembali dalam keadaan dijeda di fase yang sama, dan keputusan yang sudah disetujui tetap berlaku selama dokumennya tidak berubah. Kartu dari versi sebelumnya tidak punya fase dan memakai aturan lama.

## Branch, commit dan pull request

Satu kartu, satu branch, satu pull request (PR), satu commit di branch utama.

| Langkah | Siapa | Yang terjadi |
|---|---|---|
| Mulai | Board | Membuat branch `<id>-<judul>` dari branch utama terbaru ketika kartu masuk build |
| Commit | Engineer | Commit kecil di branch kartu, diawali ID kartu. Sisanya disimpan Atlas lewat Board |
| Ajukan PR | Atlas | Muncul di Inbox setelah pemeriksaan lulus: tujuan, bukti tes, risiko, cara membatalkan |
| **Kirim PR** | **Anda** | Board mengunggah branch lalu membuka PR. Bila PR-nya sudah ada, isinya diperbarui |
| CI | GitHub | Statusnya tampil di kartu dan dibaca ulang otomatis |
| **Merge** | **Anda** | Squash, setelah CI lulus. Untuk M dan L juga setelah G3. Tombolnya meminta ditekan dua kali |

Board menolak mengirim atau menggabungkan bila kode berbeda dari yang diperiksa, CI belum lulus, ada commit di PR yang bukan dari tim, atau ada kredensial di salah satu commit. Board tidak pernah memakai force push.

- **Pekerjaan yang belum di-commit.** Kartu baru tidak dimulai di atasnya. Bila perubahan itu memang bagian dari kartu, katakan kepada Atlas; Board membawanya ke branch kartu tanpa mengubah isinya.
- **Dua kartu.** Satu folder hanya punya satu branch aktif. Kartu lain tetap bisa diputuskan dan di-merge; dokumennya dibaca dari branch-nya sendiri.
- **CI gagal atau konflik.** Beri tahu Atlas. Perbaikannya diperiksa lagi sebelum PR diperbarui.
- **Tanpa GitHub** branch dan commit tetap dipakai, tanpa PR. Folder tanpa Git berjalan seperti sebelumnya. Repositori tanpa workflow tidak menunggu CI.
- Aturan ini berlaku di Board. Orang yang push atau merge langsung di GitHub tidak dihalangi olehnya; untuk itu aktifkan perlindungan branch di GitHub. Di GitHub Free, fitur tersebut hanya ada untuk repositori publik.

Board memakai login `gh` di komputer Anda. Yang dikirim hanya branch kartu, termasuk dokumen tugasnya di `docs/mission/<ID>/`, dan isi PR.

## Penjaga

Setiap tool yang dipanggil Atlas dan spesialis diperiksa lebih dahulu. Yang ditolak tampil sebagai **Ditolak** di Logs dan Detail agent.

- **Semua peran:** push, merge, mengirim atau menggabungkan PR, publikasi paket, deployment, CLI cloud, SSH, unggah lewat curl, menyetujui, menutup atau membuka lagi kartu, dan menyentuh data Mission.
- **Peran pemeriksa dan perencana:** semua perubahan berkas di luar `docs/mission/` dan folder temp, perubahan dependensi, dan perintah Git yang mengubah repositori. Mereka tetap boleh menjalankan tes.
- **Engineer:** boleh membaca Git, menambah dan membuat commit di branch kartu. Yang bisa membuang pekerjaan atau memindahkan branch ditolak, misalnya `reset --hard`, `checkout`, `clean`, `stash`, `rebase`, `commit --amend`, juga commit langsung ke branch utama.
- **Dokumen putusan** hanya bisa ditulis pemeriksanya: Code Reviewer, Quality Engineer, dan Security Engineer.
- **Melanjutkan agent** hanya boleh dilakukan Atlas, hanya untuk peran yang mengubah berkas proyek, di sesi dan kartu yang sama. Pemeriksa dan perancang selalu dipanggil baru, supaya penilaiannya tidak terbawa kesimpulan lama. Role yang memakai Codex atau OpenCode juga selalu baru. Pesan ke sesi Claude lain ditolak.
- **Web** hanya untuk Research, FinOps dan Security. Pencarian yang memuat nama proyek, nama pengguna, email, rahasia atau path lokal ditolak.

Bila penjaga gagal berjalan, tool ikut ditolak. Penjaga membaca perintah sebelum dijalankan; ia bukan sandbox. Skrip atau tes proyek yang dijalankan tim tetap berjalan dengan hak akun Windows Anda. Jangan menjalankan tim pada kode yang tidak Anda percayai, dan simpan kredensial produksi di luar proyek.

## Board dan keputusan

- Kartu dibuat lewat **+** di Kanban Board atau dicatat oleh Atlas. Klik kartu untuk memulai, menjeda atau menutupnya. Menjeda dan menutup meminta alasan atau bukti.
- **Inbox** berisi usulan yang menunggu Anda: Setujui, Revisi, atau Tolak. Keputusan berlaku untuk revisi yang ditampilkan; bila usulan berubah, tombolnya menolak. Tombol-tombol ini tidak menjalankan agent: tulis `lanjutkan <ID>` ke Atlas untuk meneruskan pekerjaannya. Hanya **Kirim PR** dan **Merge** yang mengubah sesuatu di luar komputer ini; keputusan lain hanya dicatat.

## Membaca aktivitas

- **Yang berdenyut sedang bekerja.** Titik dan garis tepinya meredup dan menyala di Activity, Mission Map dan Kanban Board. Kartu di Board menulis **2 agent aktif**, atau **Atlas bekerja** bila Atlas sendiri yang sedang mengerjakan. Kuning dan diam berarti menunggu keputusan Anda.
- **Activity** mengelompokkan agent per kartu, lengkap dengan hitungan selesainya. Kartu yang sedang dipakai terbuka; yang lain terlipat, klik untuk membukanya. Agent yang aktif selalu paling atas. Sisanya mengikuti pilihan di kanan atas: **Terbaru**, **Terlama** atau **Durasi**. Pilihan itu diingat.
- **Mission Map** menunjukkan perjalanan satu kartu dari fase pertama sampai terakhir. Tanda centang berarti fase sudah lewat, kotak menandai fase sekarang, dan **G1**, **G2**, **G3** adalah keputusan Anda: hijau sudah disetujui, kuning menunggu Anda. Setiap agent ada di fase tempat ia bekerja. Bila pekerjaan kembali ke fase sebelumnya, agent-nya ditandai **Putaran 2**. Pilih kartu lain dari daftar di atas peta. Pada panel yang lebar, setiap fase menjadi satu kolom.
- **Aktif** berarti panggilan dimulai dan belum melapor. **Menunggu** berarti sudah diminta tetapi belum dimulai. **Selesai** berarti Claude Code mencatat akhir panggilan; itu tidak menilai mutu hasilnya. **Tanpa hasil** berarti sesi ditutup lebih dahulu. Setelah satu jam tanpa kabar, status menjadi **Belum pasti**.
- **Dilanjutkan** berarti Atlas meneruskan engineer yang sama untuk memperbaiki pekerjaannya di kartu yang sama. Barisnya kembali **Aktif**, dan durasinya dihitung dari saat dilanjutkan.
- **Sementara** berarti induk panggilan belum terbukti. Tandanya hilang setelah Claude mengembalikan ID anak.
- **Tugas** pada halaman agent adalah kartu yang dikerjakan agent itu; klik untuk membukanya. **Tidak terkait kartu** berarti kaitannya tidak terekam dan judulnya tidak menyebut ID kartu.
- Untuk membaca percakapan sebuah agent, pilih **Buka terminal orchestrator**, ketik `/tasks`, lalu tekan Enter pada agent-nya. Yang sudah selesai ada di **Earlier in this session**. Pesan yang diketik di sana terkirim ke agent itu, jadi arahan sebaiknya tetap lewat Atlas.
- Sesi yang terminalnya sudah ditutup ada di **Riwayat sesi** pada proyeknya.
- Klik berkas pada Aktivitas tools untuk membukanya di editor. Editor mendukung UTF-8 sampai 1 MiB dan menolak menimpa berkas yang berubah di disk. Simpan sebelum menutup tab; tidak ada dialog konfirmasi.

## Data

Semua data lokal di `~/.herdr-mission`: `work.sqlite3` (kartu, sesi, aktivitas), `agents.sqlite3` (profil, versi, draft) dan `catalogs/` (katalog yang dimuat sesi), dan `engines.json` (daftar model). Mandat untuk role di Codex atau OpenCode ditaruh sebentar di `tickets/` dan dihapus begitu CLI-nya mulai; tiket yang tidak pernah dipakai dihapus setelah sehari. Kartu juga menyimpan sidik jari dokumen, daftar berkas yang berubah, serta nomor dan status PR. Hook menyimpan judul delegasi, hubungan agent, nama tool, status, waktu dan path relatif. Prompt, isi berkas, perintah shell dan transkrip tidak disimpan. Data tidak terenkripsi; jangan menaruh rahasia di judul delegasi atau system prompt.

Daftar proyek disimpan di `shared.json` milik Herdr (`mission.projects`). Space yang dibuka program lain, atau lewat Ctrl+Shift+N, tidak masuk ke daftar sampai foldernya Anda tambahkan. Space di mesin lain tampil bersama mesinnya.

Proyek dikenali dari folder absolutnya. Folder yang dipindah atau worktree lain menjadi proyek tersendiri.

## Komponen

| Mod | Isi |
|---|---|
| `mission-projects` | Brand, tombol Agent Manager, pohon proyek dan sesi, halaman tanpa proyek, status bar |
| `mission-desk` | Activity, Mission Map, Logs, Kanban Board; layanan `board.py`, `lifecycle.py`, `repo.py`, `guard.py`, `engines.py` dan `profiles.py` |
| `mission-agent`, `mission-manager`, `mission-dialog`, `mission-pane` | Detail agent, Agent Manager, dialog, header pane |
| `mission-tabs`, `mission-files`, `mission-editor` | Tab dan panel kanan, Explorer, editor |

`mission-tabs`, `mission-files` dan layout diadaptasi dari Herdr App 0.1.21; rinciannya ada di [NOTICE](../NOTICE). Berkas bawaan Herdr tidak diubah. `ui.js` sengaja sama di tujuh folder karena Herdr tidak mengizinkan impor lintas mod; sunting yang di `mission-desk`, lalu salin.

Lihat juga [pemasangan dan pemulihan](pemasangan.md) serta [rancangan rilis](rilis.md).
