"""Build a reproducible release with an explicit user-facing file list."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    "Install.command", "LICENSE", "README.md", "README.ja.md", "docs/demo.svg",
    "src/reveal.py", "src/template.wflow", "src/terminal.js", "tools/install.py",
)


def build(destination):
    destination.mkdir(exist_ok=True, parents=True)
    archive = destination / "terminal-to-finder.zip"
    with ZipFile(archive, "w") as package:
        for name in FILES:
            path = ROOT / name
            if path.resolve() != path or not path.is_file():
                raise ValueError("Expected a regular source file for " + name)
            info = ZipInfo("terminal-to-finder/" + name, (2026, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (0o100755 if name == "Install.command" else 0o100644) << 16
            package.writestr(info, path.read_bytes(), compress_type=ZIP_DEFLATED)
    with ZipFile(archive) as package:
        if package.testzip() or len(package.namelist()) != len(FILES):
            raise ValueError("Invalid archive")
    digest = sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix(".zip.sha256").write_text(digest + "  " + archive.name + "\n")
    return archive


if __name__ == "__main__":
    print(build(ROOT / "dist").name)
