"""Exercise the repository hook entrypoint against a local notification recorder."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

repo = Path(__file__).resolve().parents[1]


class Entrypoints(unittest.TestCase):
    def test_all_three_callbacks(self):
        with tempfile.TemporaryDirectory(dir=repo) as tmp:
            root = Path(tmp)
            lib = root / ".local/lib"
            lib.mkdir(parents=True)
            w = (repo / "lib/agy-notify-worker.py").read_text()
            w = w.replace('PREFIX = Path("/data/data/com.termux/files/usr/bin")', 'PREFIX = HOME')
            assert 'PREFIX = HOME' in w
            (lib / "agy-notify-worker.py").write_text(w)
            recorder = root / "termux-notification"
            recorder.write_text(
                "#!" + sys.executable + "\n"
                "import sys, json, os\n"
                'with open(os.environ["HOME"]+"/records","a") as out:\n'
                "    print(json.dumps(sys.argv[1:]), file=out)\n"
            )
            recorder.chmod(0o700)
            transcript = root/"transcript"
            transcript.write_text(json.dumps(dict(type="PLANNER_RESPONSE",content="Built the app.")))
            hook = root / "agy-notify"
            hook.write_text((repo / "bin/agy-notify").read_text().replace(
                "/data/data/com.termux/files/usr/bin/python3", sys.executable))
            for mode, payload in [
                ("agy", dict(conversationId="chat1",hookEventName="Stop",fullyIdle=True,transcriptPath=str(transcript))),
                ("claude", dict(session_id="chat2",hook_event_name="Stop",last_assistant_message="Ran tests.")),
                ("codex", {"type":"agent-turn-complete","thread-id":"chat3","last-assistant-message":"Updated docs."})
            ]:
                value = json.dumps(payload)
                args = {"agy":[],"claude":["claude"],"codex":["codex",value]}[mode]
                result = subprocess.run(["bash",hook,*args],input=value if mode!="codex" else "",text=True,
                                        capture_output=True,timeout=3,env=dict(os.environ, HOME=tmp))
                assert result.returncode==0 and not result.stderr, result
                assert result.stdout == ("{}\n" if mode=="agy" else ""), result
            out = root/"records"
            for _ in range(100):
                if out.exists() and len(out.read_text().splitlines())==3:
                    break
                time.sleep(.05)
            records = [json.loads(line) for line in out.read_text().splitlines()]
            assert len(records)==3
            assert {r[r.index("--content")+1] for r in records}=={"Built the app.","Ran tests.","Updated docs."}
            assert not list(root.glob("**/payload*"))
