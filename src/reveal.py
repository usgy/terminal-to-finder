"""Resolve a single selected path and reveal it in Finder."""
import os
import re
import subprocess
import sys
import unicodedata

HOME = os.path.expanduser("~")
ROOTS_FILE = os.path.join(HOME, ".config", "terminal-to-finder", "roots.txt")
# The installer embeds the reader only in the no-input Quick Action.
CLI_SCRIPT = None
GAP = re.compile(r"([ \t\r\n]+)")
BREAK = re.compile(r"[\r\n]")


def capture(args, seconds=3):
    result = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, timeout=seconds, check=True)
    return os.fsdecode(result.stdout).rstrip("\n")


def search_roots():
    """Read optional explicit search roots. No globbing or shell expansion."""
    roots = []
    try:
        with open(ROOTS_FILE, encoding="utf-8") as source:
            for line in source:
                name = line.strip()
                if name.startswith(("~/", "/")) and not name.startswith("//"):
                    path = os.path.normpath(HOME + name[1:] if name.startswith("~/") else name)
                    if path not in roots and os.path.isdir(path):
                        roots.append(path)
                if len(roots) >= 16:
                    break
    except FileNotFoundError:
        pass
    except (OSError, UnicodeError):
        raise ValueError("Check permissions and UTF-8 encoding for roots.txt.")
    return roots


def tty_directory(tty, nested=False):
    if not re.fullmatch(r"/dev/tty[a-zA-Z0-9]+", tty):
        return None
    rows = capture(["/bin/ps", "-t", tty[5:], "-o", "pid=,tpgid=,ucomm="])
    for row in rows.splitlines():
        fields = row.split(None, 2)
        if len(fields) != 3 or fields[0] != fields[1]:
            continue
        pid, _, name = fields
        if name in ("ssh", "mosh", "mosh-client", "sftp"):
            return None
        if name.startswith("tmux"):
            if nested:
                return None
            for exe in ("/opt/homebrew/bin/tmux", "/usr/local/bin/tmux"):
                if os.access(exe, os.X_OK):
                    clients = capture([exe, "list-clients", "-F", "#{client_tty} #{pane_tty}"])
                    for record in clients.splitlines():
                        if record.startswith(tty + " "):
                            return tty_directory(record.split(" ", 1)[1], True)
                    break
            return None
        result = capture(["/usr/sbin/lsof", "-nP", "-a", "-d", "cwd", "-Fn", "-p", pid], 2)
        return next((x[1:] for x in result.splitlines() if x.startswith("n/")), None)
    return None


def terminal_directory(tty=None):
    # Never use a background terminal as the source of a relative path.
    script = """
    ObjC.import("AppKit");
    function run() {
        const front = $.NSWorkspace.sharedWorkspace.frontmostApplication.bundleIdentifier.js;
        if (!["com.apple.Terminal", "com.apple.WorkflowServiceRunner",
              "com.apple.AutomatorRunner"].includes(front)) return "";
        const t = Application("com.apple.Terminal");
        if (!t.running() || !t.windows.length) return "";
        const w = t.windows[0];
        const tty = w.selectedTab.tty();
        return (w.id() === t.windows[0].id() && tty === t.windows[0].selectedTab.tty()) ? tty : "";
    }
    """
    try:
        if tty is None:
            t = subprocess.run(["/usr/bin/osascript", "-l", "JavaScript", "-e", script],
                               text=True, capture_output=True, timeout=45)
            if t.returncode or not t.stdout.strip():
                return None
            tty = t.stdout.strip()
        directory = tty_directory(tty)
        if not directory:
            import time
            time.sleep(0.08)
            directory = tty_directory(tty)
        return directory
    except (OSError, subprocess.SubprocessError):
        return None


def clean(text):
    if len(text) > 4096 or "\0" in text:
        raise ValueError("Select a single path (up to 4,096 characters).")
    text = re.sub(r"^open[ \t]+-R[ \t]+", "", text.strip()).strip()
    if len(text) >= 2 and text[0] in ("'", '"', chr(96)) and text[-1] == text[0]:
        text = text[1:-1]
    if not text or text.startswith("//") or re.match(r"^\w+://", text):
        raise ValueError("Select one local path or filename.")
    return text.rstrip("/") or "/"


def exists(path):
    return os.path.lexists(path)


def fold(s):
    return unicodedata.normalize("NFC", s).casefold()


def variants(part):
    bits = GAP.split(part)
    options = {bits[0]}
    for space, rest in zip(bits[1::2], bits[2::2]):
        gaps = {"", " "} if BREAK.search(space) else {"", " ", space}
        options = {left + sep + rest for left in options for sep in gaps}
        if len(options) > 512:
            raise ValueError("Too many spaces. Select a shorter path.")
    return {x for x in options if x and (x not in (".", "..") or x == part)}


def local(bases, text, repair=False):
    if not bases:
        return set()
    if not repair:
        return {p for p in (os.path.normpath(os.path.join(base, text)) for base in bases) if exists(p)}
    paths = set(bases)
    budget = 2300
    for part in text.split("/"):
        if not part:
            continue
        names = variants(part)
        budget -= len(paths) * len(names)
        if budget < 0:
            raise ValueError("Too many possibilities. Select a more specific path.")
        paths = {os.path.normpath(os.path.join(d, n)) for d in paths for n in names}
        paths = {p for p in paths if exists(p)}
        if not paths:
            break
    return paths


def spotlight(names):
    def query(name, suffix=''):
        escaped = re.sub(r'(["\\*?])', r'\\\1', name)
        return 'kMDItemFSName == "' + escaped + suffix + '"cd'
    keys = {fold(n) for n in names}
    if not keys:
        return set()
    if len(keys) > 48:
        raise ValueError("Too many line breaks. Include a parent folder.")
    # Spotlight may tokenize non-ASCII filenames. Widen the query, then check exact basenames.
    terms = {query(n) for n in names}
    for name in names:
        stem, ext = os.path.splitext(name)
        if ext and len(stem) >= 2 and not name.isascii():
            terms.add(query(stem, "*"))
    expression = " || ".join(sorted(terms))
    try:
        data = capture(["/usr/bin/mdfind", "-0", expression], 7)
    except (OSError, subprocess.SubprocessError):
        raise ValueError("Spotlight could not complete the search. Include a parent folder.")
    return {p for p in data.split("\0") if p.startswith("/")
            and "\n" not in p and fold(os.path.basename(p)) in keys}


def rank(path, cwd):
    parent = os.path.dirname(path)
    generated = any(x in path for x in ("/node_modules/", "/.git/", "/.venv/", "/.tmp-", "/Library/", "/__pycache__/"))
    if parent == cwd:
        score = 0
    elif generated:
        score = 7
    elif cwd and cwd not in ("/", HOME) and path.startswith(cwd + "/"):
        score = 2
    elif path.startswith(HOME + "/Downloads/"):
        score = 4
    elif path.startswith(HOME + "/"):
        score = 5
    else:
        score = 6
    return (score, len(path), fold(path))


def unique(paths, cwd):
    found = {}
    previous = {}
    for path in sorted(paths, key=lambda p: rank(p, cwd)):
        key = unicodedata.normalize("NFC", path)
        if key in found or not exists(path):
            continue
        lower = key.casefold()
        if lower in previous:
            try:
                if os.path.samestat(os.lstat(previous[lower]), os.lstat(path)):
                    continue
            except OSError:
                pass
        previous[lower] = path
        found[key] = path
        if len(found) > 150:
            break
    return list(found.values())


def filename(text, bases, cwd):
    bases = list(dict.fromkeys(bases + [os.path.join(HOME, "Downloads")]))
    if not BREAK.search(text):
        hits = local(bases, text)
        if text in (".", ".."):
            return unique(hits, cwd)
        hits |= spotlight({text})
        direct = unique(hits, cwd)
        if direct or not GAP.search(text):
            return direct
    hits = local(bases, text, True)
    names = variants(text)
    if len(names) <= 48:
        hits |= spotlight(names)
    elif not hits:
        raise ValueError("Too many spaces. Include a parent folder.")
    return unique(hits, cwd)


def resolve(raw, *, tty=None):
    text = clean(raw)
    if text == "~":
        return [HOME]
    explicit = text.startswith(("/", "~/"))
    # Bind relative paths to the tab from which we obtained the selection.
    cwd = None if explicit else terminal_directory(tty)
    if text.startswith("/"):
        bases, text = ["/"], text[1:]
    elif text.startswith("~/"):
        bases, text = [HOME], text[2:]
    elif text in (".", "..") or text.startswith(("./", "../")):
        if not cwd:
            raise ValueError("Cannot determine the working directory. Try a local Terminal tab or a path starting with ~/ or /.")
        bases = [cwd]
    else:
        bases = list(dict.fromkeys(([cwd] if cwd else []) + search_roots()))
    if BREAK.search(text):
        lines = [x.strip() for x in text.splitlines() if x.strip()]
        if sum(x.startswith(("/", "~/")) and exists(os.path.expanduser(x)) for x in lines[1:]) and lines and local(bases, lines[0]):
            raise ValueError("Select one path at a time.")
    if not BREAK.search(text):
        exact = local(bases, text)
        if exact and (explicit or "/" in text or text in (".", "..")):
            return unique(exact, cwd)
    escaped = re.sub(r"""\\([ ()'"&$#;!?\[\]{}])""", r"\1", text)
    if not explicit and "/" not in text and text not in (".", ".."):
        if escaped != text and not BREAK.search(text):
            direct = local(bases, text) | spotlight({text})
            if direct:
                return unique(direct, cwd)
        return filename(escaped, bases, cwd)
    if not BREAK.search(escaped) and escaped != text:
        exact = local(bases, escaped)
        if exact:
            return unique(exact, cwd)
    return unique(local(bases, escaped, True), cwd)


def dialog(script, args):
    return capture(["/usr/bin/osascript", "-e", script, "--"] + args, 600)


def choose(paths):
    if not paths:
        raise ValueError("No match. Include a parent folder or try an absolute path.")
    if len(paths) == 1:
        return paths[0]
    prompt = ("Showing the first 150 matches. Include a parent folder to narrow the search."
              if len(paths) > 150 else str(len(paths)) + " matches. Choose a location.")
    labels = [("~" + p[len(HOME):] if p.startswith(HOME + "/") else p) for p in paths[:150]]
    answer = dialog("""
    on run argv
        set candidates to items 2 thru -1 of argv
        activate
        set chosen to choose from list candidates with title "Reveal in Finder" with prompt (item 1 of argv) OK button name "Reveal in Finder" cancel button name "Cancel"
        if chosen is false then return "0"
        considering case
            repeat with i from 1 to (count candidates)
                if item i of candidates is item 1 of chosen then return i as text
            end repeat
        end considering
        return "0"
    end run
    """, [prompt] + labels)
    return paths[int(answer)-1] if answer.isdigit() and 1 <= int(answer) <= len(labels) else None


def read_terminal():
    result = capture(["/usr/bin/osascript", "-l", "JavaScript", "-e", CLI_SCRIPT], 45)
    if result == "context":
        raise ValueError("Select a path and use Terminal → Services → Reveal Selected Path in Finder. The clipboard shortcut requires a supported CLI.")
    if result == "changed":
        raise ValueError("The tab or clipboard changed. Select the path again.")
    if not result.startswith(("selected:", "ok:")):
        raise ValueError("Copy one visible path with ⌘C, then press ⌥⌘F in the same tab.")
    kind, tty, raw = result.split(":", 2)
    if not re.fullmatch(r"/dev/tty[a-zA-Z0-9]+", tty):
        raise ValueError("Cannot identify the current terminal.")
    text = clean(raw)
    if kind == "ok" and "/" not in text and "." not in text and text != "~":
        raise ValueError("Include a file extension or a leading ./ for a bare name.")
    return raw, tty


def main():
    try:
        raw = sys.stdin.buffer.read(16385).decode("utf-8")
        if CLI_SCRIPT and not raw.strip():
            raw, tty = read_terminal()
        else:
            tty = None
        path = choose(resolve(raw, tty=tty))
        if path:
            if not exists(path):
                raise ValueError("This item moved or is inaccessible.")
            subprocess.run(["/usr/bin/open", "-R", path], check=True)
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        message = str(error) if isinstance(error, ValueError) else "Cannot access Terminal or Finder. Check Automation permissions."
        dialog("""
        on run argv
            activate
            display alert "Terminal to Finder" message (item 1 of argv) buttons {"OK"} default button "OK" giving up after 10
        end run
        """, [message])


if __name__ == "__main__":
    main()
