"""Offline checks. Real Android notifications and tap actions are never invoked."""
import json
import os
from pathlib import Path
import runpy
import tempfile
import subprocess
import unittest
from unittest.mock import patch

worker = Path(__file__).resolve().parents[1] / "lib/agy-notify-worker.py"
m = runpy.run_path(str(worker))["hook"].__globals__


class Alerts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = root = Path(tmp.name)
        self.out = root / "out"
        self.state = root / "visible"
        def state():
            return {"viewing": self.state.exists(), "termux_importance": 100}
        def fake_api(*args):
            with self.out.open("a") as f:
                f.write(json.dumps(args) + "\n")
        mocks = patch.dict(m, HOME=root, CACHE=root, MUTE=root/"mute", CODEX_ALWAYS=root/"always",
                           get_termux_visibility=state, api=fake_api)
        mocks.start()
        self.addCleanup(mocks.stop)
        self.agy = dict(conversationId="ab-123", hookEventName="Stop", fullyIdle=True)
        self.claude = dict(session_id="ab-123", hook_event_name="Stop", last_assistant_message="All tests passed.")
        self.codex = {"thread-id":"01923456-1", "type":"agent-turn-complete",
                      "last-assistant-message":"**Generated** [report](file:///x)"}

    def trigger(self, agent, data):
        m["hook"](agent, data)
        while True:
            try:
                _, status = os.wait()
            except ChildProcessError:
                break
            self.assertEqual(status, 0)
            break

    def calls(self):
        if not self.out.exists():
            return []
        return [json.loads(line) for line in self.out.read_text().splitlines()]

    def test_away(self):
        self.trigger("claude", self.claude)
        self.trigger("codex", self.codex)
        self.trigger("codex", self.codex)
        self.trigger("codex", {**self.codex,"thread-id":"01923456-2"})
        calls = self.calls()
        self.assertEqual(len(calls), 3)
        self.assertIn("Claude Code · Done", calls[0])
        self.assertIn("Generated report", calls[1])
        for args in calls:
            self.assertIn("--vibrate", args)
            self.assertIn("--sound", args)
            self.assertNotIn("--image-path", args)
            self.assertIn("Mute 30 min" if args[2].startswith("codex-") else "Mute chat 30m", args)
            self.assertIn("agy_alerts", args)
        self.assertNotEqual(calls[1][2], calls[2][2])

    def test_codex_title_is_not_a_completion(self):
        for body in ('{"title":"Schedule a timer"}', '```json\n{"title": "Calendar"}\n```'):
            self.trigger("codex", {**self.codex, "last-assistant-message": body})
        self.assertFalse(self.calls())
        self.assertFalse(list(self.root.glob("last-*")))
        self.trigger("codex", {**self.codex, "cwd":"/src/Pinned",
                               "last-assistant-message":'{"result":"Updated **Pinned**."}'})
        args, = self.calls()
        self.assertIn("Codex finished · Pinned", args)
        self.assertIn("Updated Pinned.", args)
        self.assertIn("Open", args)

    def test_codex_title_in_saved_chat(self):
        directory = self.root / "sessions/2026/12/19"
        directory.mkdir(parents=True)
        (directory / "rollout-test-01923456-1.jsonl").touch()
        with patch.dict(os.environ, CODEX_HOME=str(self.root)):
            self.trigger("codex", {**self.codex, "last-assistant-message":'{"title":"Real answer"}'})
        self.assertIn("Real answer", self.calls()[0])

    def test_codex_turns(self):
        for turn in ("abc", "abc", "def"):
            self.trigger("codex", {**self.codex, "turn-id":turn})
        self.assertEqual(len(self.calls()), 2)

    def test_codex_visible_and_mute(self):
        self.state.touch()
        m["control"](["codex", "always"])
        self.trigger("codex", {**self.codex, "turn-id":"one"})
        self.trigger("claude", self.claude)
        m["MUTE"].touch()
        self.trigger("codex", {**self.codex, "turn-id":"two"})
        m["MUTE"].unlink()
        m["control"](["codex", "away"])
        self.trigger("codex", {**self.codex, "turn-id":"three"})
        self.assertEqual(len(self.calls()), 1)

    def test_one_retry(self):
        from unittest.mock import Mock
        api = Mock(side_effect=[subprocess.TimeoutExpired("termux-notification",6), None])
        with patch.dict(m, api=api):
            m["post"](m["normalize"]("codex", self.codex), "codex-123")
        self.assertEqual(api.call_count, 2)
        self.assertEqual(api.call_args_list[0], api.call_args_list[1])

    def test_viewing(self):
        self.state.touch()
        with patch.dict(os.environ, TMUX_PANE="%21"):
            for agent, data in [("claude", self.claude), ("agy", self.agy), ("codex", self.codex)]:
                self.trigger(agent, data)
        self.assertFalse(self.calls())

    def test_filters(self):
        self.trigger("agy", dict(self.agy, hookEventName="PreInvocation"))
        self.trigger("agy", dict(self.agy, fullyIdle=False))
        self.assertTrue((self.root / "turn-agy-ab-123.ts").exists())
        self.trigger("agy", self.agy)
        self.trigger("agy", dict(self.agy, terminationReason="USER_CANCELED"))
        self.trigger("claude", dict(self.claude, agent_id="sub"))
        self.trigger("claude", dict(self.claude, hook_event_name="UserPromptSubmit"))
        self.trigger("claude", self.claude)
        self.trigger("codex", {"type":"other"})
        self.assertFalse(self.calls())

    def test_question_then_done(self):
        question = {"args":{"questions":[{"question":"Which **file**?"}]}}
        self.trigger("agy", dict(self.agy, hookEventName="PreToolUse",toolCall=question))
        path = self.root / "transcript"
        reply = "Checked your screenshot (Screenshot_2025-01-01.jpg) — more\n\n### Verdict: Did it work?\n**Yes** — tests passed."
        path.write_text(json.dumps(dict(type="PLANNER_RESPONSE",content=reply)))
        self.trigger("agy", dict(self.agy, transcriptPath=str(path)))
        first, second = self.calls()
        self.assertEqual(first[2], second[2])
        self.assertIn("Which file?", first)
        self.assertIn("Yes — tests passed.", second)

    def test_stale_question(self):
        self.trigger("agy", dict(self.agy, hookEventName="PreToolUse"))
        self.state.touch()
        self.trigger("agy", dict(self.agy, terminationReason="ERROR"))
        self.assertEqual(self.calls()[-1], ["termux-notification-remove","agy-ab-123"])

    def test_mute(self):
        m["control"](["snooze", "codex-01923456-1"])
        self.trigger("codex", self.codex)
        self.trigger("claude", self.claude)
        self.assertEqual(sum(c[0]=="termux-notification" for c in self.calls()), 1)
        os.utime(self.root/"mute-codex-01923456-1", (0, 0))
        self.assertFalse(m["muted"]("codex-01923456-1"))
        m["MUTE"].touch()
        self.trigger("agy", dict(self.agy,terminationReason="ERROR"))
        self.assertEqual(sum(c[0]=="termux-notification" for c in self.calls()), 1)

    def test_errors_and_duration(self):
        self.trigger("agy",dict(self.agy,terminationReason="ERROR",fullyIdle=False,error="Build failed."))
        self.trigger("claude",dict(self.claude,hook_event_name="StopFailure",last_assistant_message="Rate limited"))
        self.assertIn("Antigravity · Error",self.calls()[0])
        self.assertIn("Claude Code · Error",self.calls()[1])
        self.assertEqual(m["duration"](162), "2m 42s")
        self.assertEqual(m["duration"](3671), "1h 1m")

    def test_private_fallback(self):
        self.trigger("agy", dict(self.agy,lastUserInput="unpublished prompt"))
        self.assertIn("Your reply is ready.", self.calls()[0])
        self.assertNotIn("unpublished prompt",str(self.calls()))

    def test_agy_subagent_suppressed_and_tmux_socket_saved(self):
        import sqlite3
        db = self.root / ".gemini/antigravity-cli/conversation_summaries.db"
        db.parent.mkdir(parents=True)
        con = sqlite3.connect(db)
        try:
            con.execute("CREATE TABLE conversation_summaries (conversation_id TEXT, title TEXT, parent_conversation_id TEXT, nesting_depth INTEGER)")
            con.execute("CREATE TABLE conversation_parents (conversation_id TEXT, parent_id TEXT)")
            con.execute("INSERT INTO conversation_summaries VALUES ('sub-1', '', 'parent-1', 1)")
            con.execute("INSERT INTO conversation_summaries VALUES ('main-1', 'Main Chat', '', 0)")
            con.commit()
        finally:
            con.close()
        self.trigger("agy", dict(self.agy, conversationId="sub-1"))
        self.trigger("agy", dict(self.agy, conversationId="sub-2", parentConversationId="parent-1"))
        self.assertFalse(self.calls())
        with patch.dict(os.environ, TMUX="/data/data/com.termux/files/usr/var/run/tmux-10519/phone-agents,20150,0", TMUX_PANE="%4"):
            self.trigger("agy", dict(self.agy, conversationId="main-1"))
        self.assertEqual(len(self.calls()), 1)
        meta = json.loads((self.root / "notif-agy-main-1.json").read_text())
        self.assertEqual(meta["tmux_target"], "%4")
        self.assertEqual(meta["tmux_socket"], "/data/data/com.termux/files/usr/var/run/tmux-10519/phone-agents")

if __name__ == "__main__":
    unittest.main()
