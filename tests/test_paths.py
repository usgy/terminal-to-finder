"""Use disposable fixture paths. No real Spotlight calls or user preferences."""
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from src import reveal as app


class Paths(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.root = self.home / "Projects"
        self.cwd = self.root / "Sample Project"
        self.cwd.mkdir(parents=True)
        self.config = self.home / "roots.txt"
        self.config.write_text("~/Projects\n", encoding="utf-8")
        mock = patch.multiple(app, HOME=str(self.home), ROOTS_FILE=str(self.config),
                              terminal_directory=lambda tty=None: str(self.cwd),
                              spotlight=lambda names: set())
        mock.start()
        self.addCleanup(mock.stop)

    def file(self, name):
        p = self.cwd / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.touch()
        return p

    def match(self, raw, *paths):
        self.assertCountEqual(app.resolve(raw), list(map(str, paths)))

    def test_paths(self):
        f = self.file("draft v2.pdf")
        for text in (str(f), "~/Projects/Sample Project/draft v2.pdf", "./draft v2.pdf",
                     "../Sample Project/draft v2.pdf", "Sample Project/draft v2.pdf",
                     'open -R "' + str(f) + '"', r"./draft\ v2.pdf", "draft v2.pdf"):
            with self.subTest(text=text):
                self.match(text, f)

    def test_directories(self):
        for text, target in [("/", "/"), ("~", self.home), (".", self.cwd), ("./", self.cwd),
                             ("..", self.root), ("~/Projects/", self.root)]:
            self.match(text, target)

    def test_readme(self):
        f = self.file("reports/quarterly review.pdf")
        self.match("reports/quarterly re\n  view.pdf", f)

    def test_wrap(self):
        f = self.file("フォルダ/日本語 会議.pdf")
        for text in ("./フォル\n  ダ/日本語 会議.pdf", "./フォルダ/日 \r\n 本語 会議.pdf",
                     "./フォルダ/日本語\n  会議.pdf", "./フォルダ/日 本語 会議.pdf",
                     "./フォルダ/ \n  日本語 会議.pdf", "./フォルダ/日本語 会\n議.pdf"):
            with self.subTest(text=text):
                self.match(text, f)

    def test_exact_spacing_first(self):
        a, b = self.file("AB C"), self.file("A BC")
        self.match("./AB C", a)
        self.match("./A B C", a, b)

    def test_duplicate_roots(self):
        a = self.file("docs/notes.md")
        b = self.file(self.root / "docs/notes.md")
        self.match("docs/notes.md", a, b)
        self.match("./docs/notes.md", a)
        self.config.unlink()
        self.match("docs/notes.md", a)

    def test_config_is_data(self):
        self.config.write_text("# comment\n$(echo test)\n./foo\n~/Projects\n~/Projects\n")
        self.assertEqual(app.search_roots(), [str(self.root)])

    def test_downloads(self):
        f = self.file(self.home / "Downloads" / "guide.pdf")
        self.match("guide.pdf", f)
        self.match("./guide.pdf")

    def test_no_cwd(self):
        f = self.file("report.txt")
        with patch.object(app, "terminal_directory", return_value=None):
            self.match("Sample Project/report.txt", f)
            for text in ("./report.txt", "../Sample Project/report.txt"):
                with self.assertRaises(ValueError):
                    app.resolve(text)

    def test_duplicate_names(self):
        a, b = self.file("name.pdf"), self.file("sub/name.pdf")
        with patch.object(app, "spotlight", return_value={str(a), str(b)}):
            self.assertEqual(app.resolve("name.pdf"), [str(a), str(b)])
            self.match("na\n me.pdf", a, b)

    def test_index_filter(self):
        a = str(self.file("note.txt"))
        raw = "\0".join([a, a + ".bak", "relative/note.txt", ""])
        with patch.object(app, "capture", return_value=raw):
            self.assertEqual(spotlight({"note.txt"}), {a})

    def test_invalid_or_multiple(self):
        a, b = self.file("one"), self.file("two")
        for text in ("", "\x00", "https://example.org", "//example.org/a", "a"*4097, f"{a}\n{b}"):
            with self.assertRaises(ValueError):
                app.resolve(text)
        self.match("./missing")

    def test_picker(self):
        with patch.object(app, "dialog", return_value="2"):
            self.assertEqual(app.choose(["/a", "/b"]), "/b")
        with patch.object(app, "dialog", return_value="0"):
            self.assertIsNone(app.choose(["/a", "/b"]))
        with self.assertRaises(ValueError):
            app.choose([])

    def test_literal_input(self):
        path = self.file('$(echo x) & ; [a] "sample".txt')
        with patch.object(app.sys, "stdin") as stdin, patch.object(app.subprocess, "run") as run:
            stdin.buffer = io.BytesIO(os.fsencode(path))
            app.main()
            run.assert_called_once_with(["/usr/bin/open", "-R", str(path)], check=True)

    def test_working_directory(self):
        with patch.object(app, "capture", side_effect=["2 4 zsh\n4 4 agy\n", "n/example"]) as cmd:
            self.assertEqual(app.tty_directory("/dev/ttys001"), "/example")
            self.assertEqual(cmd.call_args.args[0][-1], "4")
        with patch.object(app, "capture", return_value="4 4 ssh\n"):
            self.assertIsNone(app.tty_directory("/dev/ttys001"))
        self.assertIsNone(app.tty_directory("not-a-tty"))


spotlight = app.spotlight
