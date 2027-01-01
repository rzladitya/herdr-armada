# Pemasangan dan pemulihan

Memerlukan Windows, Herdr App 0.1.21 yang sedang terbuka, Claude Code, dan Python 3.9+ lewat `py -3`. Node hanya untuk tes. GitHub CLI (`gh`, sudah login) hanya untuk PR. Codex dan OpenCode opsional, hanya bila ada role yang memakainya (diuji dengan Codex 0.173 dan OpenCode 1.18). Installer tidak mengunduh apa pun; OpenCode mengunduh paket plugin-nya sendiri ke `~/.herdr-mission/opencode` saat pertama dipakai.

## Pasang atau upgrade

```powershell
git clone https://github.com/rzladitya/herdr-armada.git
cd herdr-armada
py -3 -I -X utf8 install.py
herdr-app do layout.switch --name armada   # hanya untuk pemasangan pertama
```

Sudah punya clone-nya? Jalankan `git pull`, lalu `install.py` lagi.

Installer memeriksa mod dan katalog, membuat cadangan di `~/.config/herdr-app-backups/<waktu>-before-armada-3.3.2`, menyalin paket ke `~/Documents/Armada-3.3.2`, lalu mengganti sembilan mod `mission-*` dan entri `mission-v2` di `programs.json`. Layout `mission-control-v2` diganti `armada`; bila layout lama sedang dipakai, Herdr langsung dipindahkan ke yang baru. Jika ada langkah yang gagal, keadaan semula dikembalikan. Terminal dan sesi yang berjalan tidak ditutup.

Installer juga menulis `~/.local/bin/atlas.cmd`, supaya `atlas` bisa diketik di terminal mana pun. Berkas itu tidak ditulis bila foldernya tidak ada di PATH, atau bila program lain sudah memakai nama `atlas`; alasannya ditampilkan.

Folder versi lama, misalnya `~/Documents/Armada-3.1`, tidak disentuh, karena sesi lama masih memakainya. Hapus sendiri setelah semua sesi lama ditutup dan Anda tidak perlu kembali ke versi itu.

Biarkan `~/Documents/Armada-3.3.2` di tempatnya. Launcher dan hook memakainya.

## Kembali ke versi sebelumnya

```powershell
py -3 -I -X utf8 install.py --restore "$HOME\.config\herdr-app-backups\<waktu>-before-armada-3.3.2"
```

Simpan suntingan editor dan tutup tab Agent Manager serta Agent Detail lebih dahulu. Mod, layout, entri launcher dan perintah `atlas` kembali seperti semula; entri lain di `programs.json` tidak berubah. Riwayat di `~/.herdr-mission` dipertahankan. Pakai `install.py` dari paket ini, bukan dari versi lama, supaya layout lamanya ikut kembali. v2.3 tetap bisa membaca kartu dan profil dari Armada, tetapi tidak mengenal PR: kartu yang sudah punya branch bisa ditutup tanpa merge di sana. Untuk kembali lebih jauh ke v2.2, tekan **Reset** dahulu pada role yang memakai Codex atau OpenCode. Salinannya pada waktu pemasangan ada di folder cadangan.

## Bila ada masalah

- **Semua tool ditolak dengan pesan penjaga**: penjaga tidak bisa berjalan. Pastikan `py -3` berfungsi dan folder paket masih di tempatnya, lalu buka sesi baru.
- **Fase belum selesai**: klik kartunya; yang kurang disebutkan di sana.
- **gh gagal** atau **GitHub belum terbaca**: jalankan `gh auth status` di terminal. Tidak ada yang hilang; tekan tombolnya lagi setelah beres.
- **BLOCKED. Codex** atau **BLOCKED. OpenCode**: pesan sesudahnya berasal dari CLI itu, misalnya belum login atau kuota habis. Jalankan CLI-nya sekali di terminal untuk memastikan.
- **Penjaga Mission tidak menjawab**: agent lain sengaja tidak dimulai. Periksa `py -3`.
- `herdr-app status` menampilkan kesalahan mod dan layout.
- **... bukan folder proyek**: `atlas` diketik di folder home atau akar drive. Masuk ke folder proyeknya dahulu.
- **Launcher Armada tidak ditemukan**: periksa entri `mission-v2` di `~/.config/herdr-app/programs.json`.
- **Katalog belum dapat dibuka**: buka Agent Manager. Rujukan yang rusak ditampilkan di atas formulir.
- **Katalog berubah di luar Agent Manager**: folder di `~/.herdr-mission/catalogs` disunting manual. Pindahkan folder yang disebutkan; ia dibuat ulang pada sesi berikutnya.

## Tes tanpa kuota

```powershell
py -3 -I -X utf8 tests/guard.py      # penjaga: ratusan perintah yang harus ditolak atau diizinkan
py -3 -I -X utf8 tests/enforce.py    # penjaga di dalam CLI Claude Code asli, termasuk saat ia rusak
py -3 -I -X utf8 tests/agents.py     # CLI Claude Code asli, 28 agent, server lokal sebagai pengganti model
py -3 -I -X utf8 tests/profiles.py   # Agent Manager: validasi, lapisan, versi, konflik, launcher
py -3 -I -X utf8 tests/activity.py   # hook, hubungan agent, sesi
py -3 -I -X utf8 tests/flow.py       # board, fase, gerbang, dokumen, bukti Git
py -3 -I -X utf8 tests/agentcode.py  # role di Codex dan OpenCode: CLI asli, model tiruan lokal
py -3 -I -X utf8 tests/git.py        # branch, commit, PR, CI, merge: Git asli, folder lokal sebagai pengganti GitHub
py -3 -I -X utf8 tests/installer.py  # pasang dari git clone, pulihkan, batalkan bila gagal
node tests/panel.mjs                 # berkas mod asli di atas tiruan pustaka Herdr
```

`tests/agents.py` menguji katalog bawaan dan katalog yang sudah diubah. Respons modelnya sintetis, jadi tes ini tidak menilai mutu keputusan model.

## Tes dengan model asli

Tes ini memakai kuota Claude. `--budget` membatasi biayanya. `quality.py` dan `journey.py` membuat proyek contoh di folder sementara; proyek Anda tidak disentuh.

```powershell
py -3 -I -X utf8 tests/live.py --project <folder>                       # uji tim, model bawaan
py -3 -I -X utf8 tests/live.py --project <folder> --all --model haiku   # setiap spesialis satu kali
py -3 -I -X utf8 tests/quality.py --repeat 3                             # apakah pemeriksa menemukan delapan cacat yang ditanam
py -3 -I -X utf8 tests/journey.py --budget 8                             # satu fitur kecil dari ide sampai siap rilis
py -3 -I -X utf8 tests/journey.py --pr --model opus --budget 3            # satu bug kecil sampai PR di-merge; folder lokal menggantikan GitHub
```
