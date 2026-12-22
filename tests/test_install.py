"""Test local file merging, backups and uninstall without a real phone."""
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import install


class Installer(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        state = self.home / ".local/state/termux-agent-alerts"
        patches = patch.multiple(install, HOME=self.home, STATE=state, MANIFEST=state / "install.json")
        patches.start()
        self.addCleanup(patches.stop)
        self.claude = self.home / ".claude/settings.json"
        self.claude.parent.mkdir()
        self.original = '{"theme":"dark","hooks":{"Stop":[{"hooks":[{"command":"echo ok"}]}]}}'
        self.claude.write_text(self.original)
        self.rc = self.home / ".bashrc"
        self.rc.write_text("alias somecommand='ls'\n")

    def apply(self, agents=install.AGENTS):
        with redirect_stdout(StringIO()):
            # Use the actual planning and file paths, skipping only device checks.
            with patch.object(install, "device_setup"):
                install.install(agents)

    def test_roundtrip(self):
        self.apply()
        self.apply()
        self.assertEqual(len(json.loads(self.claude.read_text())["hooks"]["Stop"]), 2)
        self.assertEqual(self.rc.read_text().count("alias codex="), 1)
        self.assertEqual((self.home / ".local/bin/codex").read_bytes(),
                         (self.home / ".local/bin/codex-alerts").read_bytes())
        self.assertEqual((self.home / ".local/lib/agy-termux-state.dex").stat().st_mode & 0o777, 0o400)
        with redirect_stdout(StringIO()):
            install.uninstall()
        self.assertEqual(self.claude.read_text(), self.original)
        self.assertEqual(self.rc.read_text(), "alias somecommand='ls'\n")
        self.assertFalse((self.home / ".gemini/config/hooks.json").exists())

    def test_existing_codex_is_preserved(self):
        path = self.home / ".local/bin/codex"
        path.parent.mkdir(parents=True)
        path.write_text("existing launcher")
        self.apply()
        self.assertEqual(path.read_text(), "existing launcher")

    def test_selected(self):
        self.apply(["agy"])
        self.assertEqual(self.claude.read_text(), self.original)
        self.assertNotIn("alias codex", self.rc.read_text())
        agy = json.loads((self.home / ".gemini/config/hooks.json").read_text())
        self.assertEqual(agy["termux-notify"]["PreToolUse"][0]["matcher"], "ask_question")

    def test_no_loss_on_edited_config(self):
        self.apply()
        self.rc.write_text("echo local edit")
        with self.assertRaises(ValueError):
            install.uninstall()
        self.assertEqual(self.rc.read_text(), "echo local edit")
        self.assertTrue((self.home / ".local/bin/agy-notify").exists())

    def test_bad_json(self):
        self.claude.write_text("broken")
        with self.assertRaises(ValueError):
            self.apply()
        self.assertFalse(install.MANIFEST.exists())

    def test_dry_run(self):
        with redirect_stdout(StringIO()):
            install.install(install.AGENTS, dry_run=True)
        self.assertFalse(install.MANIFEST.exists())
        self.assertFalse((self.home / ".local/bin/agent-alerts").exists())
