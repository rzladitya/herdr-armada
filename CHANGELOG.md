# Changelog

This project follows [Semantic Versioning](https://semver.org). The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [3.2.0] - 2027-01-01

### Added
- **Buka lagi** (reopen) on a card you closed. It returns paused in the same phase, and approved decisions still count while their documents are unchanged. Only you can do this; agents are refused.

### Changed
- **Selesai** is now **Tutup tugas** (close task), and asks for a second press when the card's phases are not finished.
- An approved card tells you to write `lanjutkan <ID>` to Atlas. It used to show **Mulai** (start), which only changed the status and led to the button that closes the card.

### Fixed
- Reviewers such as QA and Security can save scripts in the temp folder with the Write tool. They already could through a shell, and their instructions say so.

## [3.1.0] - 2027-01-01

First public release. Requires Herdr App 0.1.21 on Windows.

### Added
- Type `atlas` in any terminal to open Atlas for the project that terminal is in.
- A notice, with a button to open Atlas, when plain Claude Code runs in a project.
- Explorer shows Git marks: modified, untracked, staged and conflicted files, folders with changes, and ignored files.

### Fixed
- `install.py` failed when it was run from a git clone.
- Git marks never appeared on Windows, because Herdr and Git write folder separators differently.
- A session that never started, or was killed, stayed listed as Atlas.
- Agents could start another coding agent from the shell, outside the guard.
