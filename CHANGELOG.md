# Changelog

This project follows [Semantic Versioning](https://semver.org). The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [3.5.0] - 2027-01-01

### Added
- Markdown files open for reading, from the Explorer, beside the terminal and from the Inbox. Headings, tables, checklists, quotes and front matter are laid out, and GitHub's callouts have a name and a color. **Edit** switches to the source and **Baca** back.
- **Daftar isi** lists the headings of a document and jumps to them. It stands beside the page when there is room.
- Code in a document is colored and has a **Salin** button that copies it.
- Links work. Another file of the project opens in a tab, at the heading the link names, and a web address opens in the browser. Files outside the project and other kinds of links are refused with a message.
- **Cari**, or Ctrl+F, finds words in the document, also in tables and code.
- A document that an agent rewrites is updated on the screen by itself. Changes of yours that are not saved are never replaced; the editor says that the file changed.

### Known limits
- Pictures are shown as their name, and Mermaid diagrams as code.

## [3.4.2] - 2027-01-01

### Fixed
- An agent could be listed under the wrong card when its session had another card open. Activity, the Mission Map, the Kanban Board and the agent's page now go by the card that the title of the agent names, and use the recorded card only when the title names none. Agents that it calls in turn follow it. This also corrects agents that were recorded earlier.

## [3.4.1] - 2027-01-01

### Changed
- Measurements, simulations and load tests by QA, Security, Performance and Evaluation take at most 5 minutes per task, unless Atlas names another limit. They estimate the duration first and start with the smallest sample that can answer the question. Project tests, builds and required checks do not count towards this limit and are never skipped for it.
- Atlas asks for a measurement only when the result can change a decision, gives each one to a single role, and leaves heavy load tests to Performance.
- When a card is checked again after a fix, all automated tests still run. Manual checks cover the earlier findings and what changed.

## [3.4.0] - 2027-01-01

### Added
- Activity lists agents by card, with the number finished for each card. Agents at work are always on top, then the newest. A menu changes the order to **Terbaru** (newest), **Terlama** (oldest) or **Durasi** (duration), and is remembered. Cards fold; the card in use is open.
- Whatever runs now pulses softly: in Activity, on the Mission Map and on the Kanban Board. A card on the Board says **2 agent aktif** or **Atlas bekerja**. Cards that wait for your decision stay yellow and still.

### Changed
- Mission Map follows a card through its phases, from Discovery to Operate, with your decisions (G1, G2, G3) between them. Each agent is listed in the phase it worked in. Work that went back shows as **Putaran 2**. Earlier cards of the session can be chosen. The old map spread agents over columns that had no meaning.

### Fixed
- The count of finished agents in Activity mixed all cards of a session under the title of one card.

## [3.3.2] - 2027-01-01

### Fixed
- A file opened with **Split** in the Explorer could not be closed with the mouse. Its header now always shows enlarge and close. Close asks for a second press while the file has unsaved changes. Other Armada pages have the same buttons when they share a tab.
- The header of such a file showed the name of the tab. It now shows the file and its folder.
- **Split** opened the same file again on every click, and halved the terminal each time. A file that is already open beside the terminal is now selected instead.
- **×** on a terminal ended Atlas, or any other running program, without asking. It now asks first. An empty shell still closes at once.

### Changed
- **Split** opens the file to the right of the terminal, not below it. The next file takes its place. A file with unsaved changes stays, and the next one opens below it.
- The editor has one bar below the code instead of one above and one below, so more of the code is visible.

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
