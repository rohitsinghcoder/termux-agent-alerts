#!/data/data/com.termux/files/usr/bin/python3
"""Shared Termux notifications for Antigravity, Codex and Claude Code."""
import fcntl
import json
import os
from pathlib import Path
import re
import signal
import sqlite3
import subprocess
import sys
import time

HOME = Path.home()
BIN = HOME / ".local/bin"
CACHE = HOME / ".cache/agy-notify"
MUTE = CACHE / "all-muted"
CODEX_ALWAYS = CACHE / "codex-always"
STATE_DEX = HOME / ".local/lib/agy-termux-state.dex"
NAMES = {"agy": "Antigravity", "codex": "Codex", "claude": "Claude Code"}
CHANNEL = "agy_alerts"
PREFIX = Path("/data/data/com.termux/files/usr/bin")


def log(msg):
    # Keep prompts, reply text and conversation titles out of the log.
    try:
        with (CACHE / "notify.log").open("a+") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.seek(0)
            lines = f.readlines()[-39:]
            f.seek(0)
            f.truncate()
            f.writelines(lines)
            f.write(time.strftime("%H:%M:%S ") + msg + "\n")
    except OSError:
        pass


def get_termux_visibility() -> dict:
    """Query Android's own-UID process importance + screen/lock state via TermuxState DEX."""
    if not os.path.isfile(STATE_DEX):
        return {"viewing": False, "reason": "no_dex"}
    try:
        env = dict(os.environ)
        env.pop("LD_LIBRARY_PATH", None)
        env.pop("LD_PRELOAD", None)
        env["CLASSPATH"] = STATE_DEX
        r = subprocess.run(
            ["/system/bin/app_process", "-Xnoimage-dex2oat", "/", "TermuxState"],
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=4,
        )
        out = (r.stdout or "").strip()
        if out:
            return json.loads(out.splitlines()[-1])
    except Exception as exc:
        return {"viewing": False, "reason": f"err:{exc}"}
    return {"viewing": False, "reason": "empty"}


def text(value):
    return value.strip() if isinstance(value, str) else ""


def truncate(value, limit):
    value = " ".join(value.split())
    if len(value) <= limit:
        return value
    cut = value[:limit - 1].rsplit(" ", 1)[0]
    if len(cut) < limit * .6:
        cut = value[:limit - 1]
    return cut.rstrip(" ,;:-.") + "…"


def summary(raw, *, completion=False):
    """Prefer an explicit result section to an introductory paragraph."""
    value = re.sub(r"\x1b\[[0-9;]*[a-zA-Z]", "", raw[:12000]).replace("\0", "")
    value = re.sub(r"(?ms)^\s*```.*?(?:^\s*```|\Z)", "", value)
    value = re.sub(r"!?\[([^\]]*)\]\([^)]+\)", r"\1", value)
    value = re.sub(r"(?i)\(?`?Screenshot[_-]\d[\w.-]*\.(?:png|jpe?g|webp)`?\)?", "", value)
    value = re.sub(r"(?:file://|https?://)\S+", "", value)
    rows = []
    for line in value.splitlines():
        line = line.strip()
        if not line or line.startswith("|") or re.fullmatch(r"[-=*_]+", line):
            continue
        heading = line.startswith("#")
        line = re.sub(r"^(?:#{1,6}|>|[-*•]|\d+[.)])\s+", "", line)
        line = re.sub(r"`|\*\*|~~|(?<!\w)__(?=\S)|(?<=\S)__(?!\w)", "", line)
        line = re.sub(r"(?<!\w)\*([^*\n]+)\*(?!\w)", r"\1", line)
        line = re.sub(r"\s+", " ", line).strip()
        if completion:
            line = re.sub(r"(?i)^(?:I )?checked your screenshot\s*[—–:-]\s*", "", line)
            result = re.match(r"(?i)^(?:verdict|bottom line|short answer|result|tl;?dr)\b\s*[:—–-]?\s*(.*)$", line)
            if result:
                tail = result[1]
                if tail and not (heading and tail.endswith("?")):
                    return truncate(tail, 160)
                rows.clear()
                continue
            if heading or line.lower() in {"done", "done.", "summary:", "changes:"}:
                continue
        if line:
            rows.append(line)
        if not completion or len(rows) >= 5:
            break
    if not rows:
        return ""
    first = rows[0]
    if len(first) < 25 and len(rows) > 1 and not first.endswith("?"):
        first += " " + rows[1]
    return truncate(first, 160)


def lookup_conv_info(home: str, cid: str) -> tuple[str, bool]:
    """Return (title, is_subagent) for an Antigravity conversation ID."""
    if not cid:
        return "", False
    db_path = os.path.join(home, ".gemini", "antigravity-cli", "conversation_summaries.db")
    if not os.path.isfile(db_path):
        return "", False
    try:
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=0.5)
        try:
            row = conn.execute(
                "SELECT title, parent_conversation_id, nesting_depth "
                "FROM conversation_summaries WHERE conversation_id = ?",
                (cid,),
            ).fetchone()
            if row:
                title = (row[0] or "").strip()
                is_sub = bool((row[1] or "").strip()) or int(row[2] or 0) > 0
                return title, is_sub
            parent = conn.execute(
                "SELECT 1 FROM conversation_parents WHERE conversation_id = ?",
                (cid,),
            ).fetchone()
            return "", bool(parent)
        finally:
            conn.close()
    except Exception:
        return "", False


def lookup_conv_title(home: str, cid: str) -> str:
    return lookup_conv_info(home, cid)[0]


def read_latest_reply(tpath: str) -> str:
    if not tpath or not os.path.isfile(tpath):
        return ""
    try:
        size = os.path.getsize(tpath)
        with open(tpath, "rb") as f:
            if size > 262144:
                f.seek(size - 262144)
                f.readline()
            raw_lines = f.read().decode("utf-8", errors="replace").splitlines()
    except Exception:
        return ""

    entries = []
    for ln in raw_lines:
        ln = ln.strip()
        if not ln:
            continue
        try:
            entries.append(json.loads(ln))
        except Exception:
            continue

    for entry in reversed(entries):
        if not isinstance(entry, dict):
            continue
        etype = entry.get("type")
        if etype == "USER_INPUT":
            break
        if etype == "PLANNER_RESPONSE":
            content = text(entry.get("content"))
            if content:
                return content
    return ""


def codex_reply(body, cid):
    """Drop background title jobs before they can post or consume a cooldown."""
    value = re.sub(r"^```(?:json)?\s*|\s*```$", "", body, flags=re.I)
    array = value.startswith("[") and value.endswith("]") and "](" not in value
    if not (value.startswith("{") or array):
        return body
    try:
        obj = json.loads(value)
    except (ValueError, RecursionError):
        return ""
    if isinstance(obj, dict):
        if set(obj) == {"title"} and isinstance(obj["title"], str):
            # Background title jobs have a separate ephemeral thread. A saved
            # user chat can also legitimately ask for a JSON title. Check only
            # filenames, never the prompts or contents of session logs.
            sessions = Path(os.environ.get("CODEX_HOME") or HOME / ".codex") / "sessions"
            if re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", cid) and any(
                    sessions.glob(f"*/*/*/rollout-*-{cid}.jsonl")):
                return text(obj["title"])
            return None
        for key in ("summary", "result", "message", "answer"):
            if text(obj.get(key)):
                return text(obj[key])
    return ""  # Don't put raw structured data on the lock screen.


def normalize(agent, data):
    """Map only the three supported event formats. Ignore unknown events."""
    if agent == "codex":
        if data.get("type") != "agent-turn-complete":
            return
        cid = text(data.get("thread-id"))
        body = codex_reply(text(data.get("last-assistant-message")), cid)
        if body is None:
            log("ignored codex title")
            return
        kind = "done"
    elif agent == "claude":
        if data.get("agent_id"):
            return
        cid = text(data.get("session_id"))
        kind = {"UserPromptSubmit": "start", "Stop": "done",
                "StopFailure": "error"}.get(data.get("hook_event_name"))
        body = text(data.get("last_assistant_message")) or text(data.get("error_details"))
    else:
        if text(data.get("parentConversationId")) or text(data.get("parent_conversation_id")):
            return
        cid = text(data.get("conversationId"))
        event = data.get("hookEventName")
        body = ""
        if event == "PreInvocation":
            kind = "start"
        elif event == "PreToolUse":  # registered only for ask_question
            kind = "ask"
            tool = data.get("toolCall") or {}
            args = tool.get("args") or {}
            questions = args.get("questions") or []
            if questions and isinstance(questions[0], dict):
                body = text(questions[0].get("question"))
        elif event == "Stop":
            reason = data.get("terminationReason")
            if reason in ("USER_CANCELED", "USER_CANCELLED"):
                kind = "cancel"
            elif reason == "ERROR":
                kind = "error"
                body = text(data.get("error"))
            elif data.get("fullyIdle") is True:
                kind = "done"
            else:
                return
        else:
            return
    if not kind:
        return
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", cid):
        cid = ""
    turn = text(data.get("turn-id")) if agent == "codex" else ""
    return dict(agent=agent, cid=cid, kind=kind, body=body, cwd=text(data.get("cwd")),
                turn=turn if re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", turn) else "",
                transcript=text(data.get("transcriptPath")) if agent == "agy" else "")


def duration(seconds):
    if seconds < 60:
        return f"{seconds}s"
    m, s = divmod(seconds, 60)
    if m < 60:
        return f"{m}m {s}s" if s else f"{m}m"
    h, m = divmod(m, 60)
    return f"{h}h {m}m" if m else f"{h}h"


def card(event):
    agent, kind = event["agent"], event["kind"]
    elapsed = event.get("elapsed", 0)
    label = event.get("label") or ""
    cwd = event["cwd"]
    if not label and cwd and Path(cwd) != HOME:
        label = Path(cwd).name
    label = truncate(label.replace("\0", ""), 44)
    status, fallback, icon, vibration = {
        "done": ("Done", "Your reply is ready.", "check_circle", "150"),
        "ask": ("Needs input", "Open the chat to answer.", "help_outline", "180,80,180"),
        "error": ("Error", "Open Termux to review the error.", "error_outline", "250,100,250"),
    }[kind]
    title = f"{NAMES[agent]} · {status}"
    if elapsed and kind != "ask":
        title += " · " + duration(elapsed)
    body = summary(event["body"], completion=kind == "done") or fallback
    if agent == "codex":
        title = "Codex finished" + (" · " + truncate(label, 26) if label else "")
        return title, truncate(body, 112), icon, vibration
    if label and label.casefold() not in body.casefold():
        body += "\n" + label
    return title, body, icon, vibration


def enrich_agy(event):
    cid = event["cid"]
    if not cid:
        return
    title, is_sub = lookup_conv_info(str(HOME), cid)
    if is_sub:
        event["subagent"] = True
        return
    event["label"] = title
    if event["kind"] != "done":
        return
    path = event["transcript"] or HOME / ".gemini/antigravity-cli/brain" / cid / ".system_generated/logs/transcript.jsonl"
    for attempt in range(4):
        if attempt:
            time.sleep(.12)
        event["body"] = read_latest_reply(os.path.expanduser(path))
        if event["body"]:
            break


def agy_pid():
    pid = os.getppid()
    for _ in range(8):
        try:
            proc = Path("/proc") / str(pid)
            if (proc / "comm").read_text().strip() == "agy":
                return str(pid)
            pid = int((proc / "stat").read_text().rsplit(")", 1)[1].split()[1])
            if pid <= 1:
                break
        except (OSError, ValueError, IndexError):
            break
    return ""


def muted(nid):
    if MUTE.exists() or (nid.startswith("agy-") and (HOME / ".cache/agy-notify-mute").exists()):
        return True
    snooze = CACHE / f"mute-{nid}"
    try:
        return time.time() < snooze.stat().st_mtime + 1800
    except FileNotFoundError:
        return False


def api(command, *args):
    return subprocess.run([str(PREFIX / command), *args], stdin=subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                          timeout=6, check=True)


def post(event, nid):
    title, body, icon, vibration = card(event)
    focus = f"{BIN}/agy-focus {nid}"
    codex = event["agent"] == "codex"
    button = "Open" if codex else {"ask": "Answer", "error": "Review"}.get(event["kind"], "Open Termux")
    args = ["--id", nid, "--channel", CHANNEL, "--group", event["agent"],
            "--title", title, "--content", body, "--priority", "high", "--sound",
            "--vibrate", vibration, "--icon", icon, "--action", focus,
            "--button1", button, "--button1-action", focus]
    args += ["--button2", "Mute 30 min" if codex else "Mute chat 30m", "--button2-action", f"{BIN}/agent-alerts snooze {nid}"]
    try:
        api("termux-notification", *args)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        # A cold Termux:API service may time out. Reuse the same Android ID.
        log("retry " + event["agent"])
        time.sleep(.4)
        api("termux-notification", *args)
    log(f"sent {event['agent']} {event['kind']}")


def deliver(event, nid, stamp):
    kind, agent = event["kind"], event["agent"]
    meta = CACHE / f"notif-{nid}.json"
    if agent == "agy" and kind not in ("cancel", "short"):
        enrich_agy(event)
        if event.get("subagent"):
            log("ignored agy subagent")
            return
    skip = kind in ("cancel", "short") or muted(nid)
    always = agent == "codex" and CODEX_ALWAYS.exists()
    if not skip and not always and os.environ.get("AGY_NOTIFY_FORCE") != "1":
        state = get_termux_visibility()
        if state.get("viewing"):
            log(f"foreground {agent} {kind} suppressed")
            skip = True
        elif state.get("termux_pstate", -1) == -1 and state.get("termux_importance", -1) == -1:
            log("visibility unavailable")
    # A later Stop can overtake a question while Android is checking focus.
    with stamp.open("r") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        if f.read() != event["token"]:
            return
        if skip or muted(nid):
            if kind != "ask" and meta.exists() and json.loads(meta.read_text()).get("kind") == "ask":
                api("termux-notification-remove", nid)
                meta.unlink(missing_ok=True)
            return
        pane = os.environ.get("TMUX_PANE", "")
        tmux_sock = os.environ.get("TMUX", "").split(",", 1)[0]
        if not (tmux_sock.startswith("/") and "\n" not in tmux_sock and "\0" not in tmux_sock):
            tmux_sock = ""
        metadata = dict(kind=kind, conv_id=event["cid"] if agent == "agy" else "",
                        cwd=event["cwd"], agy_pid=event["pid"],
                        tmux_target=pane if re.fullmatch(r"%\d+", pane) else "",
                        tmux_socket=tmux_sock)
        temp = meta.with_suffix(".tmp")
        temp.write_text(json.dumps(metadata))
        temp.replace(meta)
        post(event, nid)


def hook(agent, data):
    event = normalize(agent, data)
    if not event:
        return
    kind = event["kind"]
    nid = agent + "-" + (event["cid"] or "default")
    now = time.time()
    start = CACHE / f"turn-{nid}.ts"
    if kind == "start":
        if agent == "claude" or not start.exists() or now - start.stat().st_mtime > 86400:
            start.touch()
        return
    if kind != "ask" and start.exists():
        elapsed = max(0, int(now - start.stat().st_mtime))
        start.unlink(missing_ok=True)
        event["elapsed"] = elapsed
        if kind == "done" and elapsed < int(os.getenv("AGY_NOTIFY_MIN_SEC", "5")):
            kind = event["kind"] = "short"

    event["pid"] = agy_pid() if agent == "agy" else ""
    if os.fork():
        return
    try:
        detached_delivery(event, nid, now)
    except Exception as exc:
        log(f"delivery failed {type(exc).__name__}")
        os._exit(1)
    os._exit(0)


def detached_delivery(event, nid, now):
    kind = event["kind"]
    os.setsid()
    signal.signal(signal.SIGHUP, signal.SIG_IGN)
    signal.alarm(22)
    with open(os.devnull, "r+") as devnull:
        for fd in (0, 1, 2):
            os.dup2(devnull.fileno(), fd)

    # Keep parallel Stop callbacks from buzzing twice. Never debounce ask -> done.
    stamp = CACHE / f"last-{nid}.ts"
    with stamp.open("a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        previous = f.read().split()
        turn = event["turn"]
        if len(previous) >= 2:
            age = now - float(previous[1])
            if age < 0:
                return
            if turn and len(previous) == 3:
                if previous[2] == turn:
                    return
            elif previous[0] == kind and age < int(os.getenv("AGY_NOTIFY_COOLDOWN_SEC", "3")):
                return
        event["token"] = f"{kind} {now}" + (f" {turn}" if turn else "")
        f.truncate(0)
        f.write(event["token"])
    deliver(event, nid, stamp)


def check():
    """Check the registered callbacks and device without posting a notification."""
    results = {}
    hook_path = str(BIN / "agy-notify")
    for name, path, events in [
        ("Antigravity", HOME / ".gemini/config/hooks.json", ["PreInvocation", "PreToolUse", "Stop"]),
        ("Claude Code", HOME / ".claude/settings.json", ["UserPromptSubmit", "Stop", "StopFailure"]),
    ]:
        try:
            config = json.loads(path.read_text())
            hooks = config.get("termux-notify" if name == "Antigravity" else "hooks", {})
            cli = BIN / "agy" if name == "Antigravity" else PREFIX / "claude"
            command = hook_path if name == "Antigravity" else hook_path + " claude"
            results[name] = os.access(cli, os.X_OK) and not config.get("disableAllHooks") and all(
                any(h.get("command") == command
                    for group in hooks.get(ev, []) for h in group.get("hooks", [group]))
                for ev in events)
        except (ValueError, OSError, AttributeError):
            results[name] = False
    try:
        cmd = BIN / "codex-alerts"
        results["Codex"] = os.access(cmd, os.X_OK) and all(f'alias codex="{cmd}"' in (HOME / rc).read_text()
                              for rc in (".bashrc", ".profile", ".zshrc")) and subprocess.run(
            [PREFIX / "codex", "-c", f'notify=["{hook_path}","codex"]', "features", "list"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=5).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        results["Codex"] = False
    results["Termux commands"] = all(os.access(path, os.X_OK) for path in
        [BIN / "agy-focus", BIN / "agy-notify", PREFIX / "termux-notification",
         PREFIX / "termux-notification-remove", PREFIX / "termux-toast"])
    state = get_termux_visibility()
    results["Foreground detection"] = state.get("termux_importance", -1) > 0
    for name, ok in results.items():
        print(("OK    " if ok else "CHECK ") + name)
    print("Codex alerts even while visible" if CODEX_ALWAYS.exists() else "Codex alerts when away")
    print("Alerts muted" if MUTE.exists() else "Alerts enabled")
    if (HOME / ".cache/agy-notify-mute").exists():
        print("Antigravity muted")
    snoozed = sum(1 for p in CACHE.glob("mute-*") if time.time() - p.stat().st_mtime < 1800)
    if snoozed:
        print(f"Chats muted for 30 min · {snoozed}")
    print("Termux visible" if state.get("viewing") else "Termux away or locked")
    return int(not all(results.values()))


def control(args):
    if args == ["check"]:
        return check()
    if args == ["codex", "always"]:
        CODEX_ALWAYS.touch()
        print("Codex alerts even while visible")
    elif args == ["codex", "away"]:
        CODEX_ALWAYS.unlink(missing_ok=True)
        print("Codex alerts when away")
    elif args == ["mute"]:
        MUTE.touch()
        print("All agent alerts muted")
    elif args == ["unmute"]:
        MUTE.unlink(missing_ok=True)
        (HOME / ".cache/agy-notify-mute").unlink(missing_ok=True)
        for path in CACHE.glob("mute-*"):
            path.unlink(missing_ok=True)
        print("All agent alerts enabled")
    elif len(args) == 2 and args[0] == "snooze" and re.fullmatch(r"(agy|claude|codex)-[A-Za-z0-9_-]+", args[1]):
        (CACHE / ("mute-" + args[1])).touch()
        api("termux-notification-remove", args[1])
        api("termux-toast", "Chat muted for 30 minutes")
    elif args == ["preview", "codex"]:
        post(dict(agent="codex", kind="done", cwd="", label="Preview",
                  body="Tests passed. Your update is ready to install."), "codex-preview-standalone")
    elif args == ["preview"]:
        post(dict(agent="agy", kind="done", cwd="", elapsed=162,
                  body="Preview · Your reply will appear here.", label="Termux notifications"),
             "agy-preview-standalone")
    else:
        print("Usage: agent-alerts check | mute | unmute | preview [codex] | codex always|away")
        return 1
    return 0


if __name__ == "__main__":
    CACHE.mkdir(mode=0o700, parents=True, exist_ok=True)
    if sys.argv[1:2] == ["control"]:
        sys.exit(control(sys.argv[2:]))
    try:
        source = sys.argv[2] if len(sys.argv) > 2 else "agy"
        payload = json.loads(sys.argv[3]) if source == "codex" else json.load(sys.stdin)
        if source in NAMES and isinstance(payload, dict):
            hook(source, payload)
    except Exception as exc:
        log(f"notification failed {type(exc).__name__}")
