"""Build two self-contained macOS Quick Actions from auditable source."""
import argparse
from pathlib import Path
import plistlib
import shlex
import subprocess
import tempfile
import uuid

SOURCE = Path(__file__).resolve().parents[1] / "src"
TEXT = "Reveal Selected Path in Finder"
CLI = "Terminal to Finder"
PBS = "/System/Library/CoreServices/pbs"
DEFAULTS = "/usr/bin/defaults"
KEYS = tuple(f"(null) - {title} - runWorkflowAsService" for title in (TEXT, CLI))
BINDINGS = ("@~f", "~@f")


def workflow(title):
    code = (SOURCE / "reveal.py").read_text(encoding="utf-8")
    doc = plistlib.loads((SOURCE / "template.wflow").read_bytes())
    action = doc["actions"][0]["action"]
    for field in ("UUID", "InputUUID", "OutputUUID"):
        action[field] = str(uuid.uuid5(uuid.NAMESPACE_URL, "terminal-to-finder/" + title + "/" + field)).upper()
    service = {"NSMenuItem": {"default": title}, "NSMessage": "runWorkflowAsService",
               "NSBackgroundColorName": "background", "NSIconName": "NSActionTemplate"}
    if title == TEXT:
        service["NSSendTypes"] = ["public.utf8-plain-text"]
    elif title == CLI:
        service["NSRequiredContext"] = {"NSApplicationIdentifier": "com.apple.Terminal"}
        for key in ("inputTypeIdentifier", "serviceInputTypeIdentifier"):
            doc["workflowMetaData"][key] = "com.apple.Automator.nothing"
        js = (SOURCE / "terminal.js").read_text(encoding="utf-8")
        if code.count("CLI_SCRIPT = None") != 1:
            raise ValueError("Missing reader placeholder")
        code = code.replace("CLI_SCRIPT = None", "CLI_SCRIPT = " + repr(js))
    else:
        raise ValueError("Unknown service")
    compile(code, "reveal.py", "exec")
    action["ActionParameters"]["COMMAND_STRING"] = "exec /usr/bin/python3 -I -B -c " + shlex.quote(code)
    return {"Info.plist": plistlib.dumps({"NSServices": [service]}),
            "document.wflow": plistlib.dumps(doc)}


def matches(path, files):
    if path.is_symlink() or not path.is_dir():
        return False
    contents = path / "Contents"
    if contents.is_symlink() or not contents.is_dir() or set(path.iterdir()) != {contents}:
        return False
    if set(contents.iterdir()) != {contents / name for name in files}:
        return False
    return all(not (contents / name).is_symlink() and (contents / name).is_file()
               and (contents / name).read_bytes() == data for name, data in files.items())


def apply(folder, mode):
    packages = [(folder / (title + ".workflow"), workflow(title)) for title in (TEXT, CLI)]
    if folder.is_symlink():
        raise ValueError("Use a local Services folder.")
    for path, files in packages:
        if path.is_symlink() or (path.exists() and not matches(path, files)):
            raise ValueError(f"Different files at {path.name}. Move them outside Services first.")
    if mode == "check":
        print("Both Quick Actions build successfully. No settings changed.")
        return
    if mode == "remove":
        for path, files in packages:
            if matches(path, files):
                for filename in files:
                    (path / "Contents" / filename).unlink()
                (path / "Contents").rmdir()
                path.rmdir()
        return
    folder.mkdir(exist_ok=True, parents=True)
    for path, files in packages:
        if not path.exists():
            with tempfile.TemporaryDirectory(dir=folder, prefix=".tmp-ttf-") as tmp:
                staging = Path(tmp) / path.name
                (staging / "Contents").mkdir(parents=True)
                for name, data in files.items():
                    (staging / "Contents" / name).write_bytes(data)
                if path.exists() or path.is_symlink() or not matches(staging, files):
                    raise ValueError("Services changed during installation. Try again.")
                staging.rename(path)
        if not matches(path, files):
            raise ValueError("Installation check failed for " + path.name)


def run(*args):
    return subprocess.check_output(args, stderr=subprocess.PIPE, timeout=30)


def preferences():
    try:
        return plistlib.loads(run(DEFAULTS, "export", "pbs", "-"))
    except subprocess.CalledProcessError:
        return {}


def register():
    prefs = preferences()
    status = prefs.get("NSServicesStatus", {})
    for key, entry in status.items():
        binding = entry.get("key_equivalent")
        if key not in KEYS and binding in BINDINGS:
            return False
        if key in KEYS and (binding not in (None, "", *BINDINGS) or
                            not entry.get("enabled_services_menu", True)):
            return False
    for key in KEYS:
        item = status.get(key, {})
        if item.get("key_equivalent") not in BINDINGS:
            value = plistlib.dumps(dict(item, key_equivalent="@~f")).decode()
            run(DEFAULTS, "write", "pbs", "NSServicesStatus", "-dict-add", '"' + key + '"', value)
    if not prefs.get("ServicesShortcutsPresent"):
        run(DEFAULTS, "write", "pbs", "ServicesShortcutsPresent", "-bool", "true")
    saved = preferences().get("NSServicesStatus", {})
    return all(saved.get(k, {}).get("key_equivalent") in BINDINGS for k in KEYS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true", help="Build in memory without making changes")
    group.add_argument("--uninstall", action="store_true", help="Remove this version's two Quick Actions")
    group.add_argument("--no-shortcut", action="store_true", help="Keep current key bindings")
    args = parser.parse_args()
    mode = "check" if args.check else "remove" if args.uninstall else "install"
    apply(Path.home() / "Library" / "Services", mode)
    if args.check:
        return
    run(PBS, "-update")
    if args.uninstall:
        print("Quick Actions removed. macOS may remember your shortcut preferences.")
        return
    bound = not args.no_shortcut and register()
    run(PBS, "-flush")
    run(PBS, "-update")
    if bound:
        print("Installed. Try selecting ~/Downloads in Terminal and pressing ⌥⌘F.")
    else:
        print("Installed. Set a shortcut in System Settings → Keyboard → Keyboard Shortcuts → Services.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError, plistlib.InvalidFileException) as exc:
        raise SystemExit("Terminal to Finder: " + str(exc))
