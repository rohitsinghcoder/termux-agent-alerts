# Termux Agent Alerts

[![Tests](https://github.com/rohitsinghcoder/termux-agent-alerts/actions/workflows/test.yml/badge.svg)](https://github.com/rohitsinghcoder/termux-agent-alerts/actions/workflows/test.yml)
[![Release](https://img.shields.io/github/v/release/rohitsinghcoder/termux-agent-alerts)](https://github.com/rohitsinghcoder/termux-agent-alerts/releases/latest)
[![License](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

Get an Android notification when **Antigravity, Codex CLI or Claude Code** finishes a turn in Termux. Switch apps or lock the phone while the agent works. Alerts stay quiet while Termux is visible by default. Use `agent-alerts codex always` to receive Codex replies in any app, including Termux.

<p align="center">
  <img src="docs/screens/cover.webp" width="720" alt="Android notification previews for Antigravity and Codex alerts sent from Termux">
</p>

The built-in previews show how a reply looks in the notification shade, alongside the on-device Termux integration check. Run `agent-alerts preview` or `agent-alerts preview codex` to see one on your device. Click any screenshot to view it full size.

<table>
  <tr>
    <td align="center">
      <a href="docs/screens/agy-alert.webp"><img src="docs/screens/agy-alert.webp" width="400" alt="Android notification preview for Antigravity showing Done, 2m 42s elapsed time, preview reply text, and Open Termux and Mute chat 30m actions"></a>
      <br>
      <sub>Antigravity preview (<code>agent-alerts preview</code>)</sub>
    </td>
    <td align="center">
      <a href="docs/screens/codex-alert.webp"><img src="docs/screens/codex-alert.webp" width="400" alt="Android notification preview for Codex showing Codex finished, sample reply text, and Open and Mute 30 min actions"></a>
      <br>
      <sub>Codex preview (<code>agent-alerts preview codex</code>)</sub>
    </td>
  </tr>
  <tr>
    <td colspan="2" align="center">
      <a href="docs/screens/alerts-check.webp"><img src="docs/screens/alerts-check.webp" width="540" alt="Termux terminal output of agent-alerts check showing OK status for Antigravity, Claude Code, Codex, Termux commands, and foreground detection, followed by agent-alerts preview codex"></a>
      <br>
      <sub>Termux integration checks and preview command (<code>agent-alerts check</code>)</sub>
    </td>
  </tr>
</table>

[View Termux Agent Alerts in the portfolio ↗](https://rohit-singh-dev.vercel.app/#project/termux-agent-alerts)

Each chat has one notification. A result replaces a pending question, repeated events are filtered, and each chat has its own 30-minute mute. Sound and vibration follow your Android channel settings.

## Supported events

| CLI | Alerts | Time shown | Integration |
| --- | --- | --- | --- |
| Antigravity (`agy`) | Done, question, error | When timed | `PreInvocation`, `PreToolUse` for `ask_question`, `Stop` |
| Codex (`codex`) | Done | No start event | [External notify command](https://developers.openai.com/codex/config-advanced/#notifications) |
| Claude Code (`claude`) | Done, failure | When timed | [UserPromptSubmit, Stop and StopFailure](https://code.claude.com/docs/en/hooks) |

Antigravity skips manual cancellations and waits for an idle completion. Timed completions under five seconds are quiet by default. Codex sends its final reply without a start time. The worker ignores title-only JSON from background title generation and uses the turn ID to distinguish separate replies arriving close together. For title-only JSON it checks local session filenames to recognize saved chats. An ephemeral chat returning just a JSON title is also filtered.

## Install on Android

Use a standard `com.termux` installation, Android 8 or later, and a compatible [Termux:API companion app](https://github.com/termux/termux-api). Install Termux and the companion from the same distribution source. Allow notifications for Termux:API. Install your preferred CLI separately.

```sh
pkg install git python termux-api jq procps
git clone https://github.com/rohitsinghcoder/termux-agent-alerts.git
cd termux-agent-alerts
python3 install.py --dry-run
python3 install.py
```

For just one CLI, replace the last command with `python3 install.py --agents agy`. You can also combine names such as `--agents codex claude`.

**Open a new Termux session**, then run these commands.

```sh
agent-alerts check
agent-alerts preview
```

The preview sends one sample even when Termux is visible. To test a real completion, start a longer task and switch to another app. The check examines all three integrations, so an intentionally skipped CLI may show `CHECK`.

## Day-to-day controls

| Command or action | Effect |
| --- | --- |
| Tap a notification | Open Termux and select the saved tmux pane when available |
| **Mute chat 30m** | Silence only that chat for half an hour |
| `agent-alerts mute` | Pause all three agents |
| `agent-alerts unmute` | Clear global and per-chat mutes, including the old AGY mute |
| `agent-alerts check` | Inspect hook settings, the Codex launch option and foreground detection |
| `agent-alerts preview` or `agent-alerts preview codex` | Send a sample to the Android channel |
| `agent-alerts codex always` or `agent-alerts codex away` | Show Codex alerts even while visible or restore the default. Mutes still apply. |

To tune timing, export `AGY_NOTIFY_MIN_SEC=0` to include short timed turns or `AGY_NOTIFY_COOLDOWN_SEC=5` to extend duplicate filtering from three seconds to five. Launch the CLI from that shell.

## What changes on the phone

- The installer writes scripts under `~/.local/bin` and `~/.local/lib` and creates the `agy_alerts` notification channel.
- Antigravity uses `~/.gemini/config/hooks.json`. Claude Code uses `~/.claude/settings.json`. Existing unrelated hooks are preserved.
- The installer adds the local bin directory to `.bashrc`, `.profile` and `.zshrc` where needed. For Codex it adds a `codex` alias that calls `codex-alerts`. This takes precedence over an earlier alias. If available, the installer also places the wrapper at `~/.local/bin/codex` for shells that skip aliases. It leaves any existing launcher there in place. The wrapper expects `$PREFIX/bin/codex` and probes its notification option after binary updates. If that probe fails, it starts Codex normally with a warning. Calling the binary directly bypasses alerts.
- Original files are backed up privately under `~/.local/state/termux-agent-alerts/before/`. These backups may contain sensitive settings. Keep them off GitHub.

### Privacy and device behavior

The worker formats replies locally. It uses the Antigravity transcript and title database or the reply supplied by Codex or Claude Code. The scripts do not send conversation data to a remote service. **Reply text and project names can appear on the lock screen.** Adjust Android's notification privacy settings to suit your phone.

The cache at `~/.cache/agy-notify/` contains timing files, chat identifiers, working directories and tap targets. The foreground helper queries Android screen, keyguard and process state using reflection. On some Android builds those calls may be restricted. If visibility is unknown the worker can still send an alert. Any visible, unlocked Termux pane suppresses normal alerts unless Codex is set to always notify.

Tap handling can switch attached tmux clients to the saved pane. For a closed Antigravity session it can resume the chat if no other `agy` process is running. Outside tmux, Codex and Claude Code open the current Termux terminal. Android may require permission for Termux to display over other apps.

## Updates and removal

From the cloned repository, pull updates and repeat the original install command with the same agent selection.

```sh
git pull --ff-only
python3 install.py
agent-alerts check
```

Run `python3 install.py --uninstall --dry-run` to review removal, then `python3 install.py --uninstall` to restore the backed-up files. If a managed file has been edited, removal stops so you can compare it with the backup and preserve your changes. The cache and Android channel remain. Uninstall before changing the selected agents.

## Development

The small Android helper is included so installation needs no Java toolchain. To rebuild it, use JDK 21 and Android SDK Build Tools 36.0.0. Set `ANDROID_HOME` to the SDK directory or `D8_JAR` to the path of `lib/d8.jar`.

```sh
bash android/build.sh
python3 -m unittest discover -s tests -v
```

The offline tests use temporary files, simulated CLI events and a notification recorder. They require Bash and Python 3.10+ on a system with `fork`. See the [changelog](CHANGELOG.md) for device coverage.

For a compatibility report, [open an issue](https://github.com/rohitsinghcoder/termux-agent-alerts/issues) with your Android version, CLI version and the relevant `agent-alerts check` lines. Remove chat IDs, private paths, prompts and credentials before sharing logs.

[MIT License](LICENSE) · Independent community project by [Rohit Singh](https://github.com/rohitsinghcoder).
