<div align="center">

# Termux Agent Alerts

**Smart Android notifications for Antigravity, Codex CLI, and Claude Code running in Termux.**

Reply previews, elapsed time, per-chat 30-minute snooze, and tap-to-jump-back — automatically silenced while you're watching Termux.

[![Tests](https://img.shields.io/github/actions/workflow/status/rohitsinghcoder/termux-agent-alerts/test.yml?branch=main&style=flat-square&label=tests)](https://github.com/rohitsinghcoder/termux-agent-alerts/actions/workflows/test.yml)
[![Release](https://img.shields.io/github/v/release/rohitsinghcoder/termux-agent-alerts?style=flat-square)](https://github.com/rohitsinghcoder/termux-agent-alerts/releases/latest)
[![Android 8+ / Termux](https://img.shields.io/badge/Android%208%2B-Termux-3DDC84?style=flat-square&logo=android&logoColor=white)](#getting-started)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](#development)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue?style=flat-square)](LICENSE)

<p>
  <a href="#features">Features</a> ·
  <a href="#supported-agents">Supported Agents</a> ·
  <a href="#screenshots">Screenshots</a> ·
  <a href="#how-it-works">How It Works</a> ·
  <a href="#getting-started">Getting Started</a> ·
  <a href="#cli-reference">CLI Reference</a> ·
  <a href="#privacy-and-device-behavior">Privacy</a> ·
  <a href="#development">Development</a>
</p>

<a href="docs/screens/cover.webp">
  <img src="docs/screens/cover.webp" width="780" alt="Android notification previews for Antigravity and Codex alerts sent from Termux">
</a>

<p>
  <a href="https://rohit-singh-dev.vercel.app/#project/termux-agent-alerts">View in portfolio ↗</a>
</p>

</div>

---

Running AI coding agents on Android in Termux usually means either staring at the terminal until a turn finishes or missing questions and failures once you switch apps or lock the screen.

**Termux Agent Alerts** connects native hooks from **Antigravity (`agy`)**, **Codex CLI (`codex`)**, and **Claude Code (`claude`)** to Android's notification shade through `Termux:API`. Hooks return immediately while a detached Python worker filters noise, checks whether Termux is currently visible on an unlocked screen, formats a clean local summary, and lets a single tap jump back to the right tmux pane or chat.

## Features

- **Foreground silence detection** — Queries Android's power, keyguard, and own-UID `ActivityManager` process state via a prebuilt 4 KB DEX helper (`agy-termux-state.dex`). Alerts stay quiet while Termux is visible and unlocked, with an optional `agent-alerts codex always` override.
- **One notification per conversation** — Groups alerts by `<agent>-<conversation_id>` on Android's `agy_alerts` channel. A completion or error replaces an earlier question in place, and stale questions are automatically cleared if a later event is suppressed.
- **Readable local reply previews** — Strips ANSI escapes, fenced code blocks, Markdown syntax, URLs, and screenshot filenames locally. Prioritizes explicit `Verdict`, `Bottom line`, `Short answer`, `Result`, and `TL;DR` lines, and never falls back to raw user prompts.
- **Aggressive noise & subagent filtering** — Ignores Antigravity child/nested subagents (hook metadata + read-only `conversation_summaries.db` lookup), Claude Code subagents (`agent_id`), manual cancellations, short timed turns (`< 5s`), duplicate callbacks (3s cooldown / Codex `turn-id`), and ephemeral Codex background title-generation JSON.
- **Per-chat snooze & tap-to-jump-back** — Silence any chat for 30 minutes directly from the notification action, or tap to focus Termux, switch attached/detached tmux sessions (including custom sockets), send `/resume <id>` to an idle Antigravity pane, resume a closed chat, or open ChatGPT for a managed headless Codex host.
- **Atomic, reversible setup** — `install.py` merges only the agents you choose, preserves existing hooks, writes atomically with SHA-256 tracking, backs up originals privately, and refuses to overwrite hand-edited files.

## Supported Agents

| CLI | Alerts | Elapsed time | Noise filtering | Integration |
| --- | --- | --- | --- | --- |
| **Antigravity** (`agy`) | Done, needs input (`ask_question`), error | Shown (timed) | Skips manual cancellations, non-idle `Stop`, `< 5s` turns, and child subagents | `~/.gemini/config/hooks.json` (`PreInvocation`, `PreToolUse`, `Stop`) |
| **Codex CLI** (`codex`) | Done | Not sent by CLI | Drops ephemeral `{"title": ...}` jobs, deduplicates by `turn-id`, unwraps structured JSON | [External notify command](https://developers.openai.com/codex/config-advanced/#notifications) via `codex-alerts` wrapper |
| **Claude Code** (`claude`) | Done, failure (`StopFailure`) | Shown (timed) | Skips `< 5s` turns and subagents (`agent_id`) | [Hooks](https://code.claude.com/docs/en/hooks) in `~/.claude/settings.json` (`UserPromptSubmit`, `Stop`, `StopFailure`) |

- **Distinct channel feedback** — Sound and vibration follow your Android `agy_alerts` channel settings, with separate icons and vibration patterns for completions (`150` ms), questions (`180,80,180` ms), and errors (`250,100,250` ms).
- **Codex title-only JSON handling** — When Codex returns a bare `{"title": "..."}` JSON object, the worker checks session filenames under `$CODEX_HOME/sessions/` (never reading file contents) to tell a real saved chat apart from an ephemeral background title job. An ephemeral chat returning only a JSON title is also filtered.

## Screenshots

Run `agent-alerts preview` or `agent-alerts preview codex` to post sample notifications on your own device (previews deliver even while Termux is visible). Click any image to view it full size.

<table>
  <thead>
    <tr>
      <th width="50%">Antigravity (<code>agent-alerts preview</code>)</th>
      <th width="50%">Codex CLI (<code>agent-alerts preview codex</code>)</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td align="center" valign="middle">
        <a href="docs/screens/agy-alert.webp">
          <img src="docs/screens/agy-alert.webp" width="100%" alt="Android notification preview for Antigravity showing Done, 2m 42s elapsed time, preview reply text, conversation label, and Open Termux and Mute chat 30m actions">
        </a>
      </td>
      <td align="center" valign="middle">
        <a href="docs/screens/codex-alert.webp">
          <img src="docs/screens/codex-alert.webp" width="100%" alt="Android notification preview for Codex showing Codex finished, sample reply text, and Open and Mute 30 min actions">
        </a>
      </td>
    </tr>
    <tr>
      <td align="center" valign="top">
        <sub>Elapsed time, formatted reply preview, conversation label, <b>Open Termux</b>, and <b>Mute chat 30m</b></sub>
      </td>
      <td align="center" valign="top">
        <sub>Project-scoped completion title, compact reply preview, <b>Open</b>, and <b>Mute 30 min</b></sub>
      </td>
    </tr>
  </tbody>
</table>

<p align="center">
  <a href="docs/screens/alerts-check.webp">
    <img src="docs/screens/alerts-check.webp" width="680" alt="Termux terminal output of agent-alerts check showing OK status for Antigravity, Claude Code, Codex, Termux commands, and foreground detection, followed by agent-alerts preview codex">
  </a>
  <br>
  <sub><b>On-device diagnostics (<code>agent-alerts check</code>)</b> — verifies all three CLI hooks, Termux:API commands, foreground visibility probe, and current alert mode.</sub>
</p>

## How It Works

```mermaid
flowchart TD
    subgraph CLI["Termux Agent CLIs"]
        AGY["Antigravity (PreInvocation, PreToolUse, Stop)"]
        CLAUDE["Claude Code (UserPromptSubmit, Stop, StopFailure)"]
        CODEX["Codex CLI via codex-alerts (-c notify=...)"]
    end

    AGY --> HOOK["bin/agy-notify (neutral hook, immediate exit)"]
    CLAUDE --> HOOK
    CODEX --> HOOK

    HOOK -->|"os.fork + setsid"| WORKER["lib/agy-notify-worker.py"]

    subgraph PIPELINE["Detached Worker Pipeline"]
        WORKER --> FILTER["Normalize & Filter (subagents, title JSON, min duration, cooldown)"]
        FILTER --> ENRICH["Enrich & Summarize (transcript, title DB, Markdown cleanup)"]
        ENRICH --> PROBE["TermuxState DEX (screen, keyguard, com.termux top state)"]
    end

    PROBE -->|"Viewing Termux (unlocked)"| SUPPRESS["Suppress alert & remove stale question"]
    PROBE -->|"Away, locked, or codex always"| POST["termux-notification (channel: agy_alerts, 1 card per chat)"]

    POST -->|"Tap / Open"| FOCUS["bin/agy-focus (tmux pane & socket, /resume, ChatGPT, or Termux tab)"]
    POST -->|"Mute 30m"| SNOOZE["bin/agent-alerts snooze (30-min per-chat silence)"]
```

### Delivery and tap-to-jump-back

1. **Zero-latency hook handoff** — `bin/agy-notify` exits cleanly right after `lib/agy-notify-worker.py` records timing and forks a detached session (`os.setsid()` with a 22-second watchdog). Hooks never block the agent even if `Termux:API` is cold (failed posts retry once after 400 ms using the same Android notification ID).
2. **Race-safe ordering** — Per-chat `fcntl.flock` locks prevent duplicate `Stop` callbacks from buzzing twice while allowing a newer completion to overtake an in-flight `ask_question` check.
3. **Smart focus routing (`bin/agy-focus`)** — Tapping a notification reads its saved target metadata (`~/.cache/agy-notify/notif-<id>.json`) and:
   - Opens **ChatGPT** directly when tapping a `codex` alert from a managed headless Codex host running on a `termux-agent-sessions` or `phone-agents` tmux socket.
   - Switches attached tmux clients to the saved window and pane (supporting custom `-S` tmux sockets), or attaches a detached session in a foreground Termux window.
   - Sends `/resume <conversation_id>` to an idle Antigravity TUI pane when safe (skipping permission prompts and panes already on that conversation), or resumes a closed chat via `agy -r <id>` if no other `agy` process is running.
   - Brings `com.termux` to the foreground (and switches to the exact Termux tab if local `~/PhoneAgents/terminals.py` tab switching is present), then dismisses the notification.

## Getting Started

### Prerequisites

- A standard `com.termux` installation on **Android 8.0+ (API 26+)**
- A compatible [Termux:API companion app](https://github.com/termux/termux-api) installed from the **same distribution source** as Termux, with notifications allowed
- At least one supported CLI (`agy`, `codex`, or `claude`) installed separately

### Install

```sh
pkg install git python termux-api jq procps
git clone https://github.com/rohitsinghcoder/termux-agent-alerts.git
cd termux-agent-alerts
python3 install.py --dry-run
python3 install.py
```

To wire only specific CLIs, pass `--agents` with any combination of `agy`, `codex`, and `claude`:

```sh
python3 install.py --agents agy
python3 install.py --agents codex claude
```

### Verify setup

**Open a new Termux session** so your updated `PATH` and shell aliases load, then run:

```sh
agent-alerts check
agent-alerts preview
agent-alerts preview codex
```

`agent-alerts check` inspects all three integrations, so an intentionally skipped CLI may display `CHECK`. Previews always post even while Termux is in the foreground; to test foreground suppression, start a turn longer than 5 seconds and switch to another app or lock the phone.

## CLI Reference

### Day-to-day commands and notification actions

| Command or action | Effect |
| --- | --- |
| **Tap notification** / **Open** | Bring Termux to front and jump to the saved tmux pane, chat, or ChatGPT host |
| **Mute chat 30m** / **Mute 30 min** | Silence only that conversation for 30 minutes and dismiss its card |
| `agent-alerts check` | Verify Antigravity, Claude Code, Codex, Termux:API commands, and foreground detection |
| `agent-alerts preview` | Post a sample Antigravity completion notification |
| `agent-alerts preview codex` | Post a sample Codex completion notification |
| `agent-alerts mute` | Globally pause notifications for all three agents |
| `agent-alerts unmute` | Clear global mute, legacy `~/.cache/agy-notify-mute`, and all active 30-minute chat snoozes |
| `agent-alerts codex always` | Show Codex alerts even while Termux is visible (mutes still apply) |
| `agent-alerts codex away` | Restore default foreground suppression for Codex |

### Environment variables

Export these in the shell where you launch your agent CLI:

| Variable | Default | Purpose |
| --- | --- | --- |
| `AGY_NOTIFY_MIN_SEC` | `5` | Minimum elapsed seconds for timed completions (`agy`, `claude`) to alert; set `0` to alert on fast turns |
| `AGY_NOTIFY_COOLDOWN_SEC` | `3` | Cooldown window (seconds) for suppressing duplicate callbacks of the same event kind |
| `AGY_NOTIFY_FORCE` | unset | Set `1` to bypass foreground visibility suppression (useful when testing) |
| `CODEX_HOME` | `~/.codex` | Base directory checked for `sessions/*/*/*/rollout-*-<id>.jsonl` filenames during Codex title filtering |

<details>
<summary><strong>What the installer changes on your phone</strong></summary>

- Installs executables under `~/.local/bin/` (`agent-alerts`, `agy-notify`, `agy-focus`, plus `codex-alerts` and a `~/.local/bin/codex` wrapper when Codex is selected) and worker files under `~/.local/lib/` (`agy-notify-worker.py`, `agy-termux-state.dex`).
- Creates the Android notification channel `agy_alerts` ("Agent alerts") on initial install.
- Merges hook entries into `~/.gemini/config/hooks.json` (Antigravity) and `~/.claude/settings.json` (Claude Code) while preserving unrelated hooks and settings.
- Adds `$HOME/.local/bin` to `PATH` in `.bashrc`, `.profile`, and `.zshrc` when missing. When Codex is enabled, it adds `alias codex="$HOME/.local/bin/codex-alerts"` (taking precedence over earlier aliases) and places the wrapper at `~/.local/bin/codex` for non-interactive shells and tmux launchers without replacing any pre-existing launcher there.
- `codex-alerts` expects `$PREFIX/bin/codex`, skips `-c notify=...` on utility subcommands (`app-server`, `mcp`, `features`, `--version`, `--help`), and probes the notify option once after each binary update. If the probe fails, it warns on stderr and launches Codex normally. Calling `$PREFIX/bin/codex` directly bypasses alerts.
- Stores original file backups with mode `0600` under `~/.local/state/termux-agent-alerts/before/` and a SHA-256 manifest at `~/.local/state/termux-agent-alerts/install.json`. **Backups may contain sensitive settings — keep them off GitHub.**

</details>

<details>
<summary><strong>Updating and uninstalling</strong></summary>

Pull updates from the cloned repository and re-run your original install command with the same `--agents` selection:

```sh
git pull --ff-only
python3 install.py
agent-alerts check
```

To review and remove the installation:

```sh
python3 install.py --uninstall --dry-run
python3 install.py --uninstall
```

If any managed file was hand-edited after installation, uninstall stops without deleting anything so you can compare against `~/.local/state/termux-agent-alerts/before/` and keep your edits. The `~/.cache/agy-notify/` cache and the `agy_alerts` Android channel remain after uninstall. Uninstall before changing your `--agents` selection.

</details>

## Privacy and Device Behavior

- **Local-only processing** — Reply summaries are built entirely on-device from Antigravity's local transcript/title database or the JSON payload supplied by Codex or Claude Code. Nothing is sent to an external server, and `notify.log` intentionally omits prompts, reply text, and conversation titles.
- **Lock-screen visibility** — **Reply text and project or conversation names can appear on the lock screen.** Configure Android's lock-screen notification privacy settings for `Termux:API` to match your preference.
- **Local cache (`~/.cache/agy-notify/`, mode `0700`)** — Stores turn start timestamps, cooldown stamps, active 30-minute mute markers, notification target metadata (`tmux_target`, `tmux_socket`, `conv_id`, `cwd`, `agy_pid`), and the last 40 lines of `notify.log` and `focus.log`.
- **Foreground detection & permissions** — `TermuxState` uses reflection against Android's `power`, `window`, and own-UID `ActivityManager` services. On Android builds that restrict those calls, visibility falls back to unknown and alerts are still delivered. On Android 10+, bringing Termux to the front on notification tap may require granting Termux the **Display over other apps** permission.

## Development

### Repository layout

```text
termux-agent-alerts/
├── android/
│   ├── TermuxState.java          # Own-UID foreground, screen, and keyguard probe
│   ├── agy-termux-state.dex      # Prebuilt DEX (min API 26) — no JDK needed on phone
│   └── build.sh                  # Rebuilds DEX via javac --release 8 + d8
├── bin/
│   ├── agent-alerts              # Control CLI (check, preview, mute, unmute, codex, snooze)
│   ├── agy-notify                # Neutral hook entrypoint for all three CLIs
│   ├── agy-focus                 # Notification tap router (tmux, /resume, ChatGPT, Termux)
│   └── codex-alerts              # Self-probing Codex launcher wrapper
├── lib/
│   └── agy-notify-worker.py      # Detached worker, normalizer, summarizer, and CLI controller
├── tests/
│   ├── test_agent_alerts.py      # Worker filtering, grouping, mutes, subagents, tmux metadata
│   ├── test_hook_commands.py     # End-to-end shell entrypoint test with local recorder
│   └── test_install.py           # Installer merging, dry-run, backups, edit protection
├── docs/screens/                 # Notification and diagnostics screenshots
└── install.py                    # Atomic Termux installer & uninstaller
```

### Rebuilding the Android probe and running tests

The prebuilt `android/agy-termux-state.dex` is checked in so phone installation needs no Java toolchain. To rebuild it locally, use **JDK 21** and **Android SDK Build Tools 36.0.0** (`ANDROID_HOME` set to your SDK path or `D8_JAR` pointing to `lib/d8.jar`):

```sh
bash android/build.sh
python3 -m unittest discover -s tests -v
```

The 21 offline tests use temporary directories, simulated hook payloads, and a local notification recorder — real Android notifications and tap actions are never invoked. They require **Bash** and **Python 3.10+** on a platform supporting `os.fork()`. CI also syntax-checks all shell scripts (`bash -n`) and compiles `android/TermuxState.java` with `javac --release 8`.

See [CHANGELOG.md](CHANGELOG.md) for tested device coverage. For a compatibility report, [open an issue](https://github.com/rohitsinghcoder/termux-agent-alerts/issues) with your Android version, CLI version, and relevant `agent-alerts check` lines — strip chat IDs, private paths, prompts, and credentials before sharing logs.

## Related Projects

- **[phone-agents](https://github.com/rohitsinghcoder/phone-agents)** — Zero-dependency native Android launcher, Quick Settings tiles, and home-screen shortcuts for Antigravity, Codex CLI, and Claude Code in Termux. `agy-focus` integrates with its local `terminals.py` tab switcher when installed.
- **[termux-agent-sessions](https://github.com/rohitsinghcoder/termux-agent-sessions)** — Run Antigravity, Codex CLI, and Claude Code in independent Termux tmux sessions with shared wake-lock management. `agy-focus` automatically handles its custom tmux sockets and routes managed headless Codex alerts straight to the ChatGPT Android app.

## License

[MIT License](LICENSE) · Independent community project by [Rohit Singh](https://github.com/rohitsinghcoder).
