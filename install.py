#!/usr/bin/env python3
"""Local Termux installer. Merge only the chosen agents' hook entries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
HOME = Path.home()
STATE = HOME / ".local/state/termux-agent-alerts"
MANIFEST = STATE / "install.json"
AGENTS = ("agy", "codex", "claude")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def atomic_write(path, data, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        temp = Path(out.name)
        out.write(data)
    try:
        temp.chmod(mode)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def load_json(path):
    if not path.exists():
        return {}
    doc = json.loads(path.read_text())
    if not isinstance(doc, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return doc


def merge_hooks(agent, config, hook):
    if agent == "agy":
        entry = {"type": "command", "command": str(hook), "timeout": 5}
        hooks = {"PreInvocation": [entry], "Stop": [entry],
                 "PreToolUse": [{"matcher": "ask_question", "hooks": [entry]}]}
        existing = config.setdefault("termux-notify", hooks)
        if existing != hooks:
            raise ValueError("An existing termux-notify hook differs. Review hooks.json first.")
    else:
        command = str(hook) + " claude"
        for event in ("UserPromptSubmit", "Stop", "StopFailure"):
            groups = config.setdefault("hooks", {}).setdefault(event, [])
            if not any(h.get("command") == command for g in groups for h in g.get("hooks", [])):
                groups.append({"hooks": [{"type": "command", "command": command, "timeout": 5}]})
    return (json.dumps(config, indent=2, ensure_ascii=False) + "\n").encode()


def plan(agents):
    files = {}
    for name in ("agy-notify", "agy-focus", "agent-alerts", "codex-alerts"):
        if name != "codex-alerts" or "codex" in agents:
            files[f".local/bin/{name}"] = ((ROOT / "bin" / name).read_bytes(), 0o700)
    # A shell alias alone misses non-interactive shells and tmux launchers.
    if "codex" in agents:
        shim = ".local/bin/codex"
        wrapper = files[".local/bin/codex-alerts"]
        if not (HOME / shim).exists() or shim in load_json(MANIFEST).get("files", {}):
            files[shim] = wrapper
    files[".local/lib/agy-notify-worker.py"] = ((ROOT / "lib/agy-notify-worker.py").read_bytes(), 0o700)
    files[".local/lib/agy-termux-state.dex"] = ((ROOT / "android/agy-termux-state.dex").read_bytes(), 0o400)

    for agent, name in (("agy", ".gemini/config/hooks.json"), ("claude", ".claude/settings.json")):
        if agent in agents:
            config = load_json(HOME / name)
            data = merge_hooks(agent, config, HOME / ".local/bin/agy-notify")
            files[name] = (data, 0o600)

    alias = f'alias codex="{HOME}/.local/bin/codex-alerts"'
    for name in (".bashrc", ".profile", ".zshrc"):
        path = HOME / name
        original = path.read_text() if path.exists() else ""
        lines = []
        if not any(
                "PATH=" in line and "local/bin" in line and not line.lstrip().startswith("#")
                for line in original.splitlines()):
            lines.append('export PATH="$HOME/.local/bin:$PATH"')
        if "codex" in agents and alias not in original.splitlines():
            lines.append(alias)
        if lines:
            block = "\n# Termux Agent Alerts\n" + "\n".join(lines) + "\n"
            mode = path.stat().st_mode & 0o777 if path.exists() else 0o600
            files[name] = ((original + block).encode(), mode)
    return files


def install(agents, dry_run=False):
    state = load_json(MANIFEST)
    if state and state["agents"] != list(agents):
        raise ValueError("Uninstall before changing the selection of agents.")
    files = plan(agents)
    tracked = state.setdefault("files", {})
    state["agents"] = list(agents)
    updates = {}
    for name, (data, mode) in files.items():
        path = HOME / name
        if path.is_symlink():
            raise ValueError(f"Refusing to replace symlink {path}")
        current = path.read_bytes() if path.exists() else None
        if current == data and path.stat().st_mode & 0o777 == mode:
            continue
        if name in tracked and current is not None and digest(current) != tracked[name]["installed"]:
            raise ValueError(f"Changed since installation, review {path} first.")
        if name not in tracked:
            tracked[name] = {"mode": path.stat().st_mode & 0o777 if current is not None else None}
        tracked[name]["installed"] = digest(data)
        updates[name] = data, mode, current
        print("Update" if current is not None else "Create", path)
    if dry_run:
        return
    device_setup()
    save(updates, state)


def device_setup():
    if HOME != Path("/data/data/com.termux/files/home"):
        raise ValueError("Install from a standard com.termux session.")
    for name in ("python3", "jq", "termux-notification", "termux-notification-channel",
                 "termux-toast", "termux-notification-remove", "pgrep"):
        if not shutil.which(name):
            raise ValueError(f"Missing command {name}. See the README prerequisites.")
    if not MANIFEST.exists():
        subprocess.run(["termux-notification-channel", "agy_alerts", "Agent alerts"],
                       check=True, timeout=10)


def save(updates, state):
    for name, (_, _, original) in updates.items():
        backup = STATE / "before" / name
        if original is not None and not backup.exists() and state["files"][name]["mode"] is not None:
            atomic_write(backup, original, 0o600)
    atomic_write(MANIFEST, json.dumps(state, indent=2).encode(), 0o600)
    for name, (data, mode, _) in updates.items():
        atomic_write(HOME / name, data, mode)


def uninstall(dry_run=False):
    if not MANIFEST.exists():
        print("No installation recorded.")
        return
    state = load_json(MANIFEST)
    changed = []
    for name, saved in state["files"].items():
        path = HOME / name
        if path.is_symlink() or (path.exists() and digest(path.read_bytes()) != saved["installed"]):
            changed.append(name)
    if changed:
        raise ValueError("Edited files detected. No files removed. Review " + ", ".join(changed)
                         + f" against the backups in {STATE / 'before'}.")
    for name, saved in state["files"].items():
        path = HOME / name
        backup = STATE / "before" / name
        print("Remove" if saved["mode"] is None else "Restore", path)
        if dry_run:
            continue
        if saved["mode"] is None:
            path.unlink(missing_ok=True)
        else:
            atomic_write(path, backup.read_bytes(), saved["mode"])
            backup.unlink()
    if not dry_run:
        MANIFEST.unlink()


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agents", nargs="+", choices=AGENTS, default=AGENTS)
    parser.add_argument("--uninstall", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        if args.uninstall:
            uninstall(args.dry_run)
        else:
            install(sorted(set(args.agents)), args.dry_run)
    except (ValueError, OSError, subprocess.SubprocessError, AttributeError, TypeError) as error:
        raise SystemExit(f"Setup stopped. {error}")
