# Armada

**A team of 28 coding agents inside [Herdr](https://herdr.dev), led by one orchestrator called Atlas.**

[![Tests](https://github.com/rzladitya/herdr-armada/actions/workflows/test.yml/badge.svg)](https://github.com/rzladitya/herdr-armada/actions/workflows/test.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)

[Bahasa Indonesia](README.id.md) · [Full guide](docs/panduan.md) (Indonesian) · [Changelog](CHANGELOG.md)

Armada is a layout and a set of mods for Herdr App. You describe a goal to Atlas in a Claude Code terminal. Atlas splits it up, hands the parts to specialists, and asks you when a decision is yours. The screen shows who is doing what.

![Agent Manager with the 28 profiles](docs/images/agent-manager.png)

## What you get

- **Agent Manager.** Edit every role's prompt, model, tools and allowed files. Changes are versioned and can be undone.
- **Activity, Mission Map and Logs.** See each delegation as it happens, and where a card is on its way from idea to live service. Whatever runs now pulses.
- **Kanban Board and Inbox.** One card, one branch, one pull request. Nothing is pushed or merged until you click.
- **A guard on every tool call.** Agents cannot push, merge, deploy, read `.env` files or edit files outside their role.
- **Explorer with Git marks.** `M`, `U`, `A` and `!`, as in VS Code.
- **Markdown reader.** Plans and specs are laid out for reading, with a table of contents, search, colored code and working links. They update while an agent writes.
- **Other CLIs.** A role can run on Codex or OpenCode instead of Claude Code.

![Kanban Board with cards waiting for a decision](docs/images/board.png)

| Sending a pull request | Explorer |
|---|---|
| ![Pull request waiting for approval in the Inbox](docs/images/pull-request.png) | ![Explorer with Git marks](docs/images/explorer.png) |

> The interface and the agents' prompts are in Indonesian. You can rewrite the prompts in Agent Manager; the interface has no translation yet.

## Requirements

- Windows 10 or 11
- [Herdr App](https://github.com/herdrdev/herdr-app) **0.1.21**. The installer refuses other versions, because mods depend on Herdr's internals.
- [Claude Code](https://code.claude.com/docs), signed in
- Python 3.9 or newer, available as `py -3`
- Git. Optional: [GitHub CLI](https://cli.github.com) for pull requests, Codex, OpenCode

## Install

Open Herdr, then run this in PowerShell:

```powershell
git clone https://github.com/rzladitya/herdr-armada.git
cd herdr-armada
py -3 -I -X utf8 install.py
herdr-app do layout.switch --name armada
```

The installer backs up what it replaces and prints where. It adds nine `mission-*` mods, the `armada` layout, one entry in Herdr's `programs.json`, a copy of the package in `Documents\Armada-3.5.0`, and an `atlas` command in `~\.local\bin` if that folder is on your PATH. Herdr's own files are not changed.

To upgrade, run `git pull` and `install.py` again. The previous version's folder in `Documents` stays, because open sessions still use it.

## Use

1. Press **Add project** and choose your project's folder.
2. Type `atlas` in that project's terminal, or press **New session**.
3. Tell Atlas what you want. Decisions that need you appear in **Inbox**.

`claude` still opens plain Claude Code, without the team or the guard.

## Uninstall

```powershell
py -3 -I -X utf8 install.py --restore "$HOME\.config\herdr-app-backups\<time>-before-armada-3.5.0"
```

This puts Herdr back as it was before the installation. Your cards and history stay in `~\.herdr-mission`; delete that folder if you do not want them.

## Before you use it

- Agents use your Claude quota. A team uses more than a single session.
- The guard checks tool calls before they run. It is not a sandbox: scripts and tests in your project run with your Windows account's rights. Do not use Armada on code you do not trust.
- A role set to Codex or OpenCode sends what it reads to that CLI's model provider.
- Cards, sessions and activity are stored only on your computer.

Report security problems as described in [SECURITY.md](SECURITY.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[Apache-2.0](LICENSE). Parts are adapted from Herdr App; see [NOTICE](NOTICE). Armada is a community project and is not affiliated with Herdr or Anthropic.
