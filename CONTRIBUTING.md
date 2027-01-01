# Contributing

Issues and pull requests are welcome, in English or Indonesian.

## Make a change

1. Create a branch from `main`.
2. Keep the pull request to one subject, and add or update a test for changed behaviour.
3. Run the tests below, then open the pull request. CI has to pass.

Things to know:

- `herdr/mission-desk/ui.js` is copied into six other mods, because Herdr does not allow imports between mods. Edit the one in `mission-desk`, then copy it. A test checks that they are the same. `herdr/mission-editor/md.js` is copied into `mission-files` in the same way.
- The Python services use only the standard library and must keep working on Python 3.9.
- `herdr-app check herdr/<mod>` validates a mod. It also writes `*.d.ts` and `jsconfig.json` files, which Git ignores.
- Never put real project names, paths, email addresses or keys in tests, documents or screenshots.

## Tests

These need only Python, Git and Node 22. CI runs them on Windows:

```powershell
py -3 -I -X utf8 tests/guard.py       # what the guard allows and refuses
py -3 -I -X utf8 tests/profiles.py    # Agent Manager and the launcher
py -3 -I -X utf8 tests/activity.py    # hooks and sessions
py -3 -I -X utf8 tests/flow.py        # cards, phases and gates
py -3 -I -X utf8 tests/git.py         # branch, commit, pull request, merge
py -3 -I -X utf8 tests/installer.py   # install, restore and rollback
node tests/panel.mjs                  # the mods, on stand-ins for Herdr's libraries
```

These need the CLIs installed, but no login and no quota. Run them when you change the guard, the prompts or the launcher:

```powershell
py -3 -I -X utf8 tests/agents.py      # 28 agents in the real Claude Code
py -3 -I -X utf8 tests/enforce.py     # the guard in the real Claude Code
py -3 -I -X utf8 tests/agentcode.py   # roles in the real Codex and OpenCode
```

`tests/live.py`, `tests/quality.py` and `tests/journey.py` use real models and your quota. See [docs/pemasangan.md](docs/pemasangan.md).

## License

By contributing you agree that your contribution is licensed under [Apache-2.0](LICENSE).
