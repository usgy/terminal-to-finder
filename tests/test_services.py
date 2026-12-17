"""Installer and clipboard checks with simulated macOS input."""
import json
from pathlib import Path
import plistlib
import shlex
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from src import reveal
from tools import install


class Services(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "Services"

    def test_isolated_workflows(self):
        for title in (install.TEXT, install.CLI):
            files = install.workflow(title)
            service, = plistlib.loads(files["Info.plist"])["NSServices"]
            doc = plistlib.loads(files["document.wflow"])
            command = shlex.split(doc["actions"][0]["action"]["ActionParameters"]["COMMAND_STRING"])
            self.assertEqual(command[:-1], ["exec", "/usr/bin/python3", "-I", "-B", "-c"])
            self.assertEqual("generalPasteboard" in command[-1], title == install.CLI)
            if title == install.CLI:
                self.assertNotIn("NSSendTypes", service)
                self.assertEqual(service["NSRequiredContext"]["NSApplicationIdentifier"], "com.apple.Terminal")
                for key in ("inputTypeIdentifier", "serviceInputTypeIdentifier"):
                    self.assertEqual(doc["workflowMetaData"][key], "com.apple.Automator.nothing")
            else:
                self.assertEqual(service["NSSendTypes"], ["public.utf8-plain-text"])

    def test_check_and_remove(self):
        install.apply(self.folder, "check")
        self.assertFalse(self.folder.exists())
        install.apply(self.folder, "install")
        install.apply(self.folder, "install")
        other = self.folder / "other.workflow"
        other.mkdir()
        self.assertEqual(len(list(self.folder.iterdir())), 3)
        install.apply(self.folder, "remove")
        self.assertEqual(list(self.folder.iterdir()), [other])

    def test_protect_modified_workflows(self):
        install.apply(self.folder, "install")
        changed = self.folder / (install.CLI + ".workflow") / "Contents/document.wflow"
        changed.write_text("custom")
        for mode in ("install", "remove"):
            with self.assertRaises(ValueError):
                install.apply(self.folder, mode)
            self.assertEqual(changed.read_text(), "custom")
            self.assertEqual(len(list(self.folder.iterdir())), 2)

    def test_protect_symlink(self):
        self.folder.mkdir()
        (self.folder / (install.TEXT + ".workflow")).symlink_to(self.folder / "missing")
        with self.assertRaises(ValueError):
            install.apply(self.folder, "install")

    def test_conflicts(self):
        for key, binding in (("Other", "~@f"), (install.KEYS[1], "@y")):
            prefs = {"NSServicesStatus": {key: {"key_equivalent": binding}}}
            with patch.object(install, "preferences", return_value=prefs), patch.object(install, "run") as run:
                self.assertFalse(install.register())
                run.assert_not_called()

    def test_register(self):
        prefs = {"NSServicesStatus": {"Other": {"key_equivalent": "@y"}}}

        def defaults(*args):
            self.assertEqual(args[:3], (install.DEFAULTS, "write", "pbs"))
            if args[3] == "NSServicesStatus":
                self.assertEqual(args[4], "-dict-add")
                prefs[args[3]][args[5].strip('"')] = plistlib.loads(args[6].encode())
            else:
                self.assertEqual(args[3:], ("ServicesShortcutsPresent", "-bool", "true"))
                prefs[args[3]] = True

        with patch.object(install, "preferences", return_value=prefs), patch.object(install, "run", defaults):
            self.assertTrue(install.register())
            self.assertTrue(install.register())
        self.assertEqual(prefs["NSServicesStatus"]["Other"], {"key_equivalent": "@y"})

    def test_invalid_reader_responses(self):
        for result in ("changed", "context", "empty", "mismatch", "ok:invalid:/tmp/a", "ok:/dev/ttys001:token"):
            with patch.object(reveal, "capture", return_value=result), self.assertRaises(ValueError):
                reveal.read_terminal()


@unittest.skipUnless(sys.platform == "darwin", "JavaScript for Automation requires macOS")
class Terminal(unittest.TestCase):
    def simulate(self, rows, expected, *, allow=False, screen=" /tmp/test.pdf ",
                 text="/tmp/test.pdf", selection="", front="com.apple.Terminal", change=False):
        js = (install.SOURCE / "terminal.js").read_text()
        js = js[:js.index("    const task = ")] + "    const rows = " + json.dumps(rows) + ";\n" + js[js.index("    for (const row of rows"):]
        js = js.replace("$.NSWorkspace.sharedWorkspace.frontmostApplication.bundleIdentifier.js", json.dumps(front))
        js = js.replace('const term = Application("com.apple.Terminal");', '''
            const tab = {tty:()=>"/dev/ttys001", contents:()=>''' + json.dumps(screen) + '''};
            const term = {running:()=>true,windows:[{id:()=>1,selectedTab:tab}]};''')
        js = js[:js.index("        if ($.AXIsProcessTrusted())")] + "        { const native = " + json.dumps(selection) + ";\n" + js[js.index("            if (typeof native"):]
        board = ('const board={changeCount:1,stringForType:()=>$(' + json.dumps(text) + ')};'
                 if allow else 'throw Error("unexpected clipboard read");')
        js = js.replace("const board = $.NSPasteboard.generalPasteboard;", board)
        if change:
            js = js.replace("const count = board.changeCount;", "const count = 0;")
        for token in ("generalPasteboard", "Application(", "NSTask", "NSWorkspace"):
            self.assertNotIn(token, js)
        output = subprocess.check_output(["/usr/bin/osascript", "-l", "JavaScript", "-e", js],
                                         timeout=10, text=True)
        self.assertEqual(output.rstrip("\n"), expected)

    def test_foreground_clis(self):
        for name in ("codex", "claude", "/opt/bin/agy", "antigravity-cli", "claude-code"):
            with self.subTest(name=name):
                self.simulate("1 2 zsh\n2 2 " + name, "ok:/dev/ttys001:/tmp/test.pdf", allow=True)

    def test_unrelated_processes(self):
        for name in ("1 1 zsh", "1 1 agy-mcp-bridge", "1 1 ssh\n2 1 claude", "1 1 codex-helper"):
            self.simulate(name, "context")
        self.simulate("1 1 claude", "context", front="com.apple.finder")

    def test_native_first(self):
        self.simulate("1 1 agy", "selected:/dev/ttys001:./sample", selection="./sample")

    def test_wrapped_non_ascii(self):
        raw = "./データ/レポ\n  ート.pdf"
        self.simulate("1 1 agy", "ok:/dev/ttys001:" + raw, text=raw,
                      screen="./テ\u3099ータ/レポート.pdf", allow=True)

    def test_changed_or_stale(self):
        self.simulate("1 1 claude", "changed", allow=True, change=True)
        self.simulate("1 1 codex", "mismatch", allow=True, screen="something else")
        self.simulate("1 1 agy", "empty", allow=True, text="")
