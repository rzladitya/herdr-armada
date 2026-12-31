# Changelog

This project follows [Semantic Versioning](https://semver.org). The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [3.3.1] - 2027-01-01

### Fixed
- The detail page of an agent showed the card of the whole session under **Tugas**, or **Belum ada kartu tugas**. It now shows the card that agent worked on, also after the session moved to another card. Agents recorded without a link are matched by the card ID in their title. Click the card to open it.

## [3.3.0] - 2027-01-01

### Added
- Atlas can continue the engineer that wrote the code when a check finds something to fix, or when that engineer stopped early. The engineer keeps what it already knows. Reviewers, testers, security and designers always start fresh, and the guard enforces this: only roles that may change project files, in the same session, on the same card. Messages to any other Claude session are refused.
- Activity shows a continued agent as working again (**Dilanjutkan**), with its new task and its time counted from there.

### Fixed
- A card lost its link to the session after its first command, such as moving to the next phase. The sidebar and Activity then said **Belum ada kartu tugas**, and calls were not recorded under the card. The link now lasts while the card is active.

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
