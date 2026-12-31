# Security

Please do not report security problems in a public issue. Use [private vulnerability reporting](https://github.com/rzladitya/herdr-armada/security/advisories/new) instead. Include the command or steps, what you expected, and the version. Remove keys and private project content first.

Fixes go into the latest version only.

## What counts

- An agent doing something the guard should refuse: pushing, merging, deploying, reading `.env` files or keys, or changing files outside its role.
- A pull request being sent or merged without your click in the Board.
- Prompts, code or personal data being stored or sent somewhere the documentation does not mention.

## Known limits

The guard reads a tool call before it runs; it is not a sandbox. Scripts and tests that agents run in your project have your Windows account's rights and can do anything you can. Do not use Armada on code you do not trust.
