# ClaudeChanger

A tiny desktop app (Python + Tkinter, no installs) that keeps your **prompts on your PC**
and opens **claude.ai in a separate browser profile per account**, so you can sign in once
per account and stay signed in.

> Unofficial. Not affiliated with or endorsed by Anthropic.

## Features
- Local prompt library: create, search, reorder (drag), copy, delete. Auto-saves.
- Account profiles: each opens claude.ai in its own Brave / Chrome / Edge window with its own saved login.
- Rename, add and remove profiles. Prompts are shared by every profile.
- Open Web also copies your open prompt - paste it with Ctrl+V.
- Dark, Claude-style layout. No console window (`.pyw`).

## Run
Requires Python 3.8+ with Tkinter (included in the standard Windows installer). Nothing to install.

Double-click `claude_changer.pyw`, or run `python claude_changer.pyw`.

## Where your data lives
Everything personal is stored **outside this repo**, in your home folder:

`~/.morphy_prompts/` (on Windows: `C:\Users\<you>\.morphy_prompts`)

- `prompts.json` - your prompts
- `settings.json` - profile names
- `profiles/<id>/browser` - each profile's browser login data (keep private, never share or commit)
- `crash.log` - only written if the app crashes

The app makes no network requests and has no API keys. It only launches your browser at `https://claude.ai/new`.

## Fair use
Use it only with accounts you own. It is a convenience for keeping separate logins (for example personal and work),
not a way to get around usage limits or Anthropic's terms.

## Tests
`python tests/test_claude_changer.py`

## License
Public domain (Unlicense) - no copyright, free for anyone to use. See `LICENSE`.
