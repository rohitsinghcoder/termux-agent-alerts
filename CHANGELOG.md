# Changelog

## v1.0.0 · 2026-12-19

First public release for Termux on Android.

- Receive completion alerts from Antigravity, Codex CLI and Claude Code.
- See Antigravity questions and errors, plus Claude Code failures.
- Stay quiet while Termux is in the foreground and the phone is unlocked.
- Read a compact reply preview, open Termux or mute that chat for 30 minutes.
- Return to the saved tmux pane when available.
- Check setup after CLI upgrades with `agent-alerts check`.
- Install selected integrations and back up settings with `install.py`.

The Android notification card and visibility helper were tested on a OnePlus 15.
The three hook formats were tested with simulated payloads. Android builds and CLI
updates may change foreground detection or callback behavior.
