# Armada

**Tim berisi 28 agent di dalam [Herdr](https://herdr.dev), dipimpin satu orchestrator bernama Atlas.**

[English](README.md) · [Panduan lengkap](docs/panduan.md) · [Pemasangan dan masalah umum](docs/pemasangan.md) · [Perubahan](CHANGELOG.md)

Armada adalah layout dan kumpulan mod untuk Herdr App. Anda menulis tujuan kepada Atlas di terminal Claude Code. Atlas membaginya, menugaskan spesialis, dan bertanya bila keputusannya milik Anda. Layar menunjukkan siapa mengerjakan apa.

![Agent Manager dengan 28 profil](docs/images/agent-manager.png)

## Isinya

- **Agent Manager.** Ubah prompt, model, tools dan berkas yang boleh diubah setiap role. Setiap perubahan punya versi dan bisa dikembalikan.
- **Activity, Mission Map dan Logs.** Lihat setiap delegasi ketika terjadi.
- **Kanban Board dan Inbox.** Satu kartu, satu branch, satu pull request. Tidak ada yang di-push atau di-merge sebelum Anda menekan tombolnya.
- **Penjaga pada setiap tool.** Agent tidak bisa push, merge, deploy, membaca `.env`, atau mengubah berkas di luar perannya.
- **Explorer dengan tanda Git.** `M`, `U`, `A` dan `!` seperti di VS Code.
- **Pembaca Markdown.** Rencana dan spesifikasi tampil rapi, dengan daftar isi, pencarian, kode berwarna dan tautan yang bisa diklik. Isinya ikut berubah saat agent menulis.
- **CLI lain.** Sebuah role bisa memakai Codex atau OpenCode sebagai ganti Claude Code.

![Kanban Board dengan kartu yang menunggu keputusan](docs/images/board.png)

## Yang dibutuhkan

- Windows 10 atau 11
- [Herdr App](https://github.com/herdrdev/herdr-app) **0.1.21**. Pemasang menolak versi lain, karena mod bergantung pada bagian dalam Herdr.
- [Claude Code](https://code.claude.com/docs) yang sudah login
- Python 3.9 atau lebih baru, bisa dipanggil dengan `py -3`
- Git. Opsional: [GitHub CLI](https://cli.github.com) untuk pull request, Codex, OpenCode

## Pasang

Buka Herdr, lalu jalankan di PowerShell:

```powershell
git clone https://github.com/rzladitya/herdr-armada.git
cd herdr-armada
py -3 -I -X utf8 install.py
herdr-app do layout.switch --name armada
```

Pemasang mencadangkan yang digantinya dan menampilkan lokasinya. Berkas bawaan Herdr tidak diubah. Untuk memperbarui, jalankan `git pull` lalu `install.py` lagi. Rinciannya, cara kembali ke keadaan semula, dan masalah umum ada di [docs/pemasangan.md](docs/pemasangan.md).

## Pakai

1. Tekan **Add project** dan pilih folder proyek Anda.
2. Ketik `atlas` di terminal proyek itu, atau tekan **New session**.
3. Tulis tujuan Anda. Keputusan yang membutuhkan Anda muncul di **Inbox**.

`claude` tetap membuka Claude Code biasa, tanpa tim dan tanpa penjaga.

## Sebelum memakainya

- Agent memakai kuota Claude Anda. Satu tim memakai lebih banyak daripada satu sesi biasa.
- Penjaga memeriksa tool sebelum dijalankan. Ia bukan sandbox: skrip dan tes di proyek berjalan dengan hak akun Windows Anda. Jangan memakai Armada pada kode yang tidak Anda percayai.
- Role yang memakai Codex atau OpenCode mengirim isi yang dibacanya ke penyedia model CLI itu.
- Kartu, sesi dan aktivitas hanya disimpan di komputer Anda.

## Ikut mengembangkan dan lisensi

Lihat [CONTRIBUTING.md](CONTRIBUTING.md) dan [SECURITY.md](SECURITY.md). Lisensinya [Apache-2.0](LICENSE); sebagian diadaptasi dari Herdr App, lihat [NOTICE](NOTICE). Armada adalah proyek komunitas dan tidak berafiliasi dengan Herdr maupun Anthropic.
